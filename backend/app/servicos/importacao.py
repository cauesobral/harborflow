import logging
from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta
from typing import Any

from pymongo.errors import DuplicateKeyError, PyMongoError

from app.banco import Documento
from app.dominio.anuncio import MESMA_VIAGEM, Anuncio
from app.dominio.escala import SituacaoDaEscala, TipoDeAtracacao
from app.integracoes.listas_de_navios import ListaDeNavios, ListaIndisponivel
from app.repositorios.escalas import RepositorioDeEscalas
from app.repositorios.importacoes import RepositorioDeImportacoes
from app.repositorios.navios import RepositorioDeNavios
from app.servicos.conversao import (
    com_mudanca_na_chegada,
    dados_da_viagem,
    diferencas_do_anuncio,
)

logger = logging.getLogger(__name__)

VALIDADE = timedelta(hours=1)
ESPERA_APOS_FALHA = timedelta(minutes=10)
# As listas vão meses à frente; mais que isto não cabe no plano de berços
ANTECEDENCIA = timedelta(days=7)
ATRASO_MAXIMO = timedelta(days=1)
# Depois disso, um navio anunciado em que ninguém mexeu sai dos esperados
ESQUECIDO_APOS = timedelta(days=2)
DO_CADASTRO = ("nome", "comprimento_m", "capacidade", "boca_m", "arqueacao_bruta")


class ServicoDeImportacao:
    """Traz os navios esperados das listas publicadas pelos portos.

    Só mexe em quem ainda é esperado: a chegada e o que vem depois são registrados pelo
    controlador. O que o operador alterou à mão fica como está.
    """

    def __init__(
        self,
        importacoes: RepositorioDeImportacoes,
        escalas: RepositorioDeEscalas,
        navios: RepositorioDeNavios,
        listas: Mapping[str, ListaDeNavios],
    ) -> None:
        self._importacoes = importacoes
        self._escalas = escalas
        self._navios = navios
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

    def _importar(self, porto_id: str, anuncios: list[Anuncio], agora: datetime) -> None:
        conhecidas = self._escalas.das_viagens(
            porto_id,
            chaves=[chave for anuncio in anuncios for chave in anuncio.chaves],
            imos=[anuncio.imo for anuncio in anuncios],
            desde=agora - ATRASO_MAXIMO - MESMA_VIAGEM,
        )
        viagens = [(anuncio, _escala_da_viagem(anuncio, conhecidas)) for anuncio in anuncios]
        viagens = [
            (anuncio, escala)
            for anuncio, escala in viagens
            if escala or -ATRASO_MAXIMO <= anuncio.chegada_prevista - agora <= ANTECEDENCIA
        ]
        if viagens:
            self._navios.completar([anuncio for anuncio, _ in viagens], agora)
        cadastro = self._navios.por_imos([anuncio.imo for anuncio, _ in viagens])
        for anuncio, escala in viagens:
            try:
                if escala is None:
                    self._escalas.inserir(_nova_escala(porto_id, anuncio, cadastro[anuncio.imo]))
                elif escala["situacao"] == SituacaoDaEscala.ESPERADA:
                    campos = _atualizacao(escala, anuncio, cadastro[anuncio.imo])
                    # Se um operador mexer no navio ao mesmo tempo, fica para a próxima vez
                    self._escalas.alterar(escala, com_mudanca_na_chegada(escala, campos, agora))
            except DuplicateKeyError:
                logger.info("Viagem %s já está em outra escala", anuncio.chaves)
        self._esquecer(porto_id, agora)

    def _esquecer(self, porto_id: str, agora: datetime) -> None:
        for escala in self._escalas.listar(porto_id, SituacaoDaEscala.ESPERADA):
            intocada = (
                "importacao" in escala
                and not diferencas_do_anuncio(escala)
                and not escala["anuencias"]
                and escala["tipo_de_atracacao"] == TipoDeAtracacao.SEQUENCIAL
            )
            if intocada and agora - escala["chegada_prevista"] > ESQUECIDO_APOS:
                self._escalas.excluir(escala)


def _escala_da_viagem(anuncio: Anuncio, escalas: Iterable[Documento]) -> Documento | None:
    """Pelo número da viagem ou, em quem foi incluído à mão, pelo navio e pela data."""
    do_navio = []
    for escala in escalas:
        if set(anuncio.chaves) & set(escala.get("importacao", {}).get("chaves", [])):
            return escala
        if escala["navio"].get("imo") == anuncio.imo:
            do_navio.append(escala)
    for escala in do_navio:
        data = escala.get("chegou_em") or escala["chegada_prevista"]
        if abs(data - anuncio.chegada_prevista) <= MESMA_VIAGEM:
            return escala
    return None


def _nova_escala(porto_id: str, anuncio: Anuncio, navio: Documento) -> Documento:
    viagem = _viagem(anuncio)
    return {
        "porto_id": porto_id,
        "navio": {"imo": anuncio.imo, **{campo: navio.get(campo) for campo in DO_CADASTRO}},
        **viagem,
        "carga": {**viagem["carga"], "origem": "", "destino": ""},
        "tipo_de_atracacao": TipoDeAtracacao.SEQUENCIAL,
        "anuencias": [],
        "situacao": SituacaoDaEscala.ESPERADA,
        "importacao": _importacao(anuncio),
    }


def _atualizacao(escala: Documento, anuncio: Anuncio, navio: Documento) -> Documento:
    """Segue o porto só nos dados que ainda são os que ele tinha informado antes."""
    atual = dados_da_viagem(escala)
    anterior = escala.get("importacao", {}).get("recebido", {})
    campos: Documento = {"importacao": _importacao(anuncio)}
    for campo, valor in _viagem(anuncio).items():
        if campo in anterior and atual[campo] == anterior[campo]:
            campos[campo] = {**escala["carga"], **valor} if campo == "carga" else valor
    for campo in DO_CADASTRO:
        if escala["navio"].get(campo) is None and navio.get(campo) is not None:
            campos[f"navio.{campo}"] = navio[campo]
    return campos


def _viagem(anuncio: Anuncio) -> Documento:
    return {
        "chegada_prevista": anuncio.chegada_prevista,
        "calado_m": anuncio.calado_m,
        "carga": {"tipo": anuncio.tipo_carga, "volume": anuncio.volume},
    }


def _importacao(anuncio: Anuncio) -> Documento:
    return {
        "chaves": list(anuncio.chaves),
        "recebido": _viagem(anuncio),
        "mercadorias": anuncio.mercadorias,
    }
