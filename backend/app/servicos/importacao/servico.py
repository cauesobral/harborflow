import logging
from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta
from typing import Any

from pymongo.errors import DuplicateKeyError, PyMongoError

from app.banco import Documento
from app.dominio.anuncio import MESMA_VIAGEM, Anuncio, Leitura
from app.dominio.escala import SituacaoDaEscala, TipoDeAtracacao
from app.integracoes.listas_de_navios import ListaDeNavios, ListaIndisponivel
from app.repositorios.bercos import RepositorioDeBercos
from app.repositorios.escalas import RepositorioDeEscalas
from app.repositorios.importacoes import RepositorioDeImportacoes
from app.repositorios.navios import RepositorioDeNavios
from app.servicos.conversao import com_mudanca_na_chegada, dados_da_viagem
from app.servicos.importacao.mudanca import dados_do_navio, mudanca_da_escala, nova_escala
from app.servicos.importacao.viagens import ATRASO_MAXIMO, entra_agora, escalas_das_viagens

logger = logging.getLogger(__name__)

VALIDADE = timedelta(hours=1)
ESPERA_APOS_FALHA = timedelta(minutes=10)
# Depois disso, um navio anunciado em que ninguém mexeu sai dos esperados
ESQUECIDO_APOS = timedelta(days=2)
# O navio pode sumir de uma página do porto pouco antes de aparecer na outra
SUMIU_DA_FILA_APOS = timedelta(hours=6)


class ServicoDeImportacao:
    """Traz das listas publicadas pelos portos os navios esperados, a fila e os berços ocupados.

    O navio só avança: a lista nunca desfaz um evento que alguém registrou aqui. O que o operador
    alterou à mão fica como está, e o que o porto não informa fica nulo.
    """

    def __init__(
        self,
        importacoes: RepositorioDeImportacoes,
        escalas: RepositorioDeEscalas,
        navios: RepositorioDeNavios,
        bercos: RepositorioDeBercos,
        listas: Mapping[str, ListaDeNavios],
    ) -> None:
        self._importacoes = importacoes
        self._escalas = escalas
        self._navios = navios
        self._bercos = bercos
        self._listas = listas

    def atualizar(self, porto_id: str, agora: datetime) -> dict[str, Any]:
        """Importa se já passou uma hora da última vez, e diz de quando são os dados."""
        lista = self._listas.get(porto_id)
        if lista is None:
            return {"disponivel": False, "atualizada_em": None, "importou": False, "falhou": False}
        importou = False
        if self._importacoes.reservar(porto_id, agora, ESPERA_APOS_FALHA):
            try:
                self._importar(porto_id, lista.buscar(agora), agora)
                self._importacoes.concluir(porto_id, agora, VALIDADE)
                importou = True
            except (ListaIndisponivel, PyMongoError) as erro:
                logger.warning("Importação de %s falhou: %s", porto_id, erro)
                self._importacoes.falhar(porto_id, agora)
        estado = self._importacoes.por_porto(porto_id) or {}
        return {
            "disponivel": True,
            "atualizada_em": estado.get("atualizada_em"),
            "importou": importou,
            "falhou": "falhou_em" in estado,
        }

    def _importar(self, porto_id: str, leitura: Leitura, agora: datetime) -> None:
        anuncios = leitura.anuncios
        conhecidas = self._escalas.das_viagens(
            porto_id,
            chaves=[chave for anuncio in anuncios for chave in anuncio.chaves],
            imos=[anuncio.imo for anuncio in anuncios if anuncio.imo],
            desde=agora - ATRASO_MAXIMO - MESMA_VIAGEM,
        )
        viagens = escalas_das_viagens(anuncios, conhecidas, agora)
        reconhecidas = {escala["_id"] for _, escala in viagens if escala}
        viagens = [
            (anuncio, escala)
            for anuncio, escala in viagens
            if escala or entra_agora(anuncio, agora)
        ]
        com_imo = [anuncio for anuncio, _ in viagens if anuncio.imo]
        if com_imo:
            self._navios.completar(com_imo, agora)
        cadastro = self._navios.por_imos([anuncio.imo for anuncio in com_imo if anuncio.imo])
        bercos = self._bercos_do_porto(porto_id, [anuncio for anuncio, _ in viagens], leitura)

        # Quem saiu libera o berço antes de o seguinte ocupá-lo
        for conhecida in conhecidas:
            if conhecida["_id"] not in reconhecidas:
                self._sumiu(conhecida, agora)
        for anuncio, escala in sorted(viagens, key=lambda viagem: _continua_no_berco(*viagem)):
            navio = cadastro.get(anuncio.imo or "") or dados_do_navio(anuncio)
            berco = bercos.get(anuncio.berco) if anuncio.berco else None
            try:
                if escala is None:
                    self._escalas.inserir(nova_escala(porto_id, anuncio, navio, berco, agora))
                elif mudanca := mudanca_da_escala(escala, anuncio, navio, berco, agora):
                    # Se um operador mexer no navio ao mesmo tempo, fica para a próxima vez
                    self._escalas.alterar(
                        escala,
                        com_mudanca_na_chegada(escala, mudanca.campos, agora),
                        mudanca.registros,
                        mudanca.remover,
                    )
            except DuplicateKeyError:
                logger.info("%s: o berço ou a viagem já está em outra escala", anuncio.nome)

    def _bercos_do_porto(
        self, porto_id: str, anuncios: Iterable[Anuncio], leitura: Leitura
    ) -> dict[str, Documento]:
        """Os berços pelo nome que o porto usa. Cadastra o que o porto citar e ainda não existir."""
        bercos = {
            berco.get("nome_no_porto") or berco["identificador"]: berco
            for berco in self._bercos.listar(porto_id)
        }
        for anuncio in anuncios:
            if anuncio.berco and anuncio.berco not in bercos and _usou_berco(anuncio):
                bercos[anuncio.berco] = self._bercos.inserir(
                    {
                        "porto_id": porto_id,
                        "identificador": anuncio.berco,
                        "nome_no_porto": anuncio.berco,
                        "comprimento_max_m": None,
                        "calado_max_m": None,
                        "tipos_carga": [anuncio.tipo_carga],
                        "em_manutencao": False,
                    }
                )
        self._bercos.marcar_sem_carga(
            porto_id,
            {
                bercos[nome]["_id"]: navio
                for nome, navio in leitura.sem_carga.items()
                if nome in bercos
            },
        )
        return bercos

    def _sumiu(self, escala: Documento, agora: datetime) -> None:
        """Trata quem estava em uma lista do porto e não está mais em nenhuma."""
        importacao = escala.get("importacao")
        if importacao is None:
            return
        no_porto = importacao["recebido"].get("situacao")
        if escala["situacao"] == no_porto == SituacaoDaEscala.ATRACADA:
            # Saiu do berço, mas o porto não informou a hora
            self._escalas.alterar(escala, {"situacao": SituacaoDaEscala.CONCLUIDA})
            return
        if escala["situacao"] == no_porto == SituacaoDaEscala.NA_FILA:
            esquecida = agora - importacao["visto_em"] > SUMIU_DA_FILA_APOS
        else:
            esquecida = (
                escala["situacao"] == SituacaoDaEscala.ESPERADA
                and agora - escala["chegada_prevista"] > ESQUECIDO_APOS
            )
        # Não se sabe o que houve com ele, então não vira histórico
        if esquecida and _intocada(escala):
            self._escalas.excluir(escala)


def _usou_berco(anuncio: Anuncio) -> bool:
    """Se o berço é onde o navio está ou esteve, e não só uma indicação."""
    return (
        anuncio.situacao in (SituacaoDaEscala.ATRACADA, SituacaoDaEscala.CONCLUIDA)
        or anuncio.saiu_em is not None
    )


def _intocada(escala: Documento) -> bool:
    """Se ninguém trabalhou na escala depois da importação."""
    recebido = escala["importacao"]["recebido"]
    return (
        all(recebido.get(c, v) == v for c, v in dados_da_viagem(escala).items())
        and not escala["anuencias"]
        and escala["tipo_de_atracacao"] == TipoDeAtracacao.SEQUENCIAL
        and all(registro["usuario_id"] is None for registro in escala.get("registros", []))
    )


def _continua_no_berco(anuncio: Anuncio, escala: Documento | None) -> bool:
    """Falso em quem está deixando um berço, para ser tratado antes."""
    if escala is None or escala["situacao"] != SituacaoDaEscala.ATRACADA:
        return True
    recebido = escala.get("importacao", {}).get("recebido", {})
    return anuncio.situacao == SituacaoDaEscala.ATRACADA and anuncio.berco == recebido.get("berco")
