import logging
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from pymongo.errors import DuplicateKeyError, PyMongoError

from app.banco import Documento
from app.dominio.anuncio import MESMA_VIAGEM, Anuncio, Leitura
from app.dominio.escala import SituacaoDaEscala, TipoDeAtracacao
from app.dominio.movimentacao import Evento
from app.integracoes.listas_de_navios import ListaDeNavios, ListaIndisponivel
from app.repositorios.bercos import RepositorioDeBercos
from app.repositorios.escalas import RepositorioDeEscalas
from app.repositorios.importacoes import RepositorioDeImportacoes
from app.repositorios.navios import RepositorioDeNavios
from app.servicos.conversao import (
    com_mudanca_na_chegada,
    dados_da_viagem,
)

logger = logging.getLogger(__name__)

VALIDADE = timedelta(hours=1)
ESPERA_APOS_FALHA = timedelta(minutes=10)
# As listas vão meses à frente; mais que isto não cabe no plano de berços
ANTECEDENCIA = timedelta(days=7)
ATRASO_MAXIMO = timedelta(days=1)
# Depois disso, um navio anunciado em que ninguém mexeu sai dos esperados
ESQUECIDO_APOS = timedelta(days=2)
# O navio pode sumir de uma página do porto pouco antes de aparecer na outra
SUMIU_DA_FILA_APOS = timedelta(hours=6)
ETAPAS = (
    SituacaoDaEscala.ESPERADA,
    SituacaoDaEscala.NA_FILA,
    SituacaoDaEscala.ATRACADA,
    SituacaoDaEscala.CONCLUIDA,
)
DO_CADASTRO = ("nome", "comprimento_m", "capacidade", "boca_m", "arqueacao_bruta")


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
        viagens = _escalas_das_viagens(anuncios, conhecidas, agora)
        reconhecidas = {escala["_id"] for _, escala in viagens if escala}
        viagens = [
            (anuncio, escala) for anuncio, escala in viagens if escala or _entra(anuncio, agora)
        ]
        com_imo = [anuncio for anuncio, _ in viagens if anuncio.imo]
        if com_imo:
            self._navios.completar(com_imo, agora)
        cadastro = self._navios.por_imos([anuncio.imo for anuncio in com_imo])
        bercos = self._bercos_do_porto(porto_id, [anuncio for anuncio, _ in viagens], leitura)

        # Quem saiu libera o berço antes de o seguinte ocupá-lo
        for escala in conhecidas:
            if escala["_id"] not in reconhecidas:
                self._sumiu(escala, agora)
        for anuncio, escala in sorted(viagens, key=lambda viagem: _continua_no_berco(*viagem)):
            navio = cadastro.get(anuncio.imo) or _do_anuncio(anuncio)
            berco = bercos.get(anuncio.berco) if anuncio.berco else None
            try:
                if escala is None:
                    self._escalas.inserir(_nova_escala(porto_id, anuncio, navio, berco, agora))
                elif mudanca := _mudanca(escala, anuncio, navio, berco, agora):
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


@dataclass(slots=True)
class _Mudanca:
    agora: datetime
    campos: Documento = field(default_factory=dict)
    registros: list[Documento] = field(default_factory=list)
    remover: list[str] = field(default_factory=list)

    def registrar(
        self, evento: Evento, em: datetime | None, corrige: datetime | None = None
    ) -> None:
        """Guarda no diário da escala o que o porto informou. Sem a hora, não há o que registrar."""
        if em is None:
            return
        self.registros.append(
            {
                "evento": evento,
                "ocorrido_em": em,
                "registrado_em": self.agora,
                "usuario_id": None,
                "corrige": corrige,
                "motivo": None,
            }
        )


def _entra(anuncio: Anuncio, agora: datetime) -> bool:
    if anuncio.situacao != SituacaoDaEscala.ESPERADA:
        return True
    return (
        anuncio.chegada_prevista is not None
        and -ATRASO_MAXIMO <= anuncio.chegada_prevista - agora <= ANTECEDENCIA
    )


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


def _escalas_das_viagens(
    anuncios: Iterable[Anuncio], escalas: Sequence[Documento], agora: datetime
) -> list[tuple[Anuncio, Documento | None]]:
    """A escala de cada anúncio, sem usar a mesma para dois."""
    livres = {escala["_id"]: escala for escala in escalas}
    viagens = []
    for anuncio in anuncios:
        escala = _escala_da_viagem(anuncio, livres.values(), agora)
        if escala:
            del livres[escala["_id"]]
        viagens.append((anuncio, escala))
    return viagens


def _escala_da_viagem(
    anuncio: Anuncio, escalas: Iterable[Documento], agora: datetime
) -> Documento | None:
    """Pelo número da viagem ou, sem ele, pelo navio e pela data."""
    do_navio = []
    for escala in escalas:
        if set(anuncio.chaves) & set(escala.get("importacao", {}).get("chaves", [])):
            return escala
        if _mesmo_navio(anuncio, escala):
            do_navio.append(escala)
    if anuncio.no_porto:
        # Um navio só pode estar em um lugar do porto, qualquer que seja a data
        for escala in do_navio:
            if escala["situacao"] in (SituacaoDaEscala.NA_FILA, SituacaoDaEscala.ATRACADA):
                return escala
    referencia = anuncio.data or agora
    for escala in do_navio:
        data = escala.get("chegou_em") or escala.get("chegada_prevista")
        if data and abs(data - referencia) <= MESMA_VIAGEM:
            return escala
    return None


def _mesmo_navio(anuncio: Anuncio, escala: Documento) -> bool:
    imo = escala["navio"].get("imo")
    if anuncio.imo and imo:
        return anuncio.imo == imo
    # A página dos atracados de Santos só traz o nome. Vale para quem ainda não saiu
    encerradas = (SituacaoDaEscala.CONCLUIDA, SituacaoDaEscala.CANCELADA)
    return (
        escala["navio"]["nome"].casefold() == anuncio.nome.casefold()
        and escala["situacao"] not in encerradas
    )


def _do_anuncio(anuncio: Anuncio) -> Documento:
    return {campo: getattr(anuncio, campo, None) for campo in DO_CADASTRO}


def _nova_escala(
    porto_id: str,
    anuncio: Anuncio,
    navio: Documento,
    berco: Documento | None,
    agora: datetime,
) -> Documento:
    nova: Documento = {
        "porto_id": porto_id,
        "navio": {"imo": anuncio.imo, **{campo: navio.get(campo) for campo in DO_CADASTRO}},
        "calado_m": anuncio.calado_m,
        "carga": {
            "tipo": anuncio.tipo_carga,
            "volume": anuncio.volume,
            "origem": "",
            "destino": "",
        },
        "tipo_de_atracacao": TipoDeAtracacao.SEQUENCIAL,
        "anuencias": [],
        "situacao": SituacaoDaEscala.ESPERADA,
        "importacao": _importacao(None, anuncio, agora),
    }
    if anuncio.chegada_prevista:
        nova["chegada_prevista"] = anuncio.chegada_prevista
    mudanca = _avanco(nova, anuncio, berco, agora)
    return {**nova, **mudanca.campos, "registros": mudanca.registros}


def _mudanca(
    escala: Documento,
    anuncio: Anuncio,
    navio: Documento,
    berco: Documento | None,
    agora: datetime,
) -> _Mudanca | None:
    """O que a lista muda na escala, ou None se a escala já está à frente dela."""
    if escala["situacao"] == SituacaoDaEscala.CANCELADA:
        return None
    if _saiu_por_engano(escala, anuncio):
        campos: Documento = {"situacao": SituacaoDaEscala.ATRACADA}
        return _Mudanca(agora, {**campos, "importacao": _importacao(escala, anuncio, agora)})
    mudanca = _avanco(escala, anuncio, berco, agora)
    situacao = mudanca.campos.get("situacao", escala["situacao"])
    if situacao != anuncio.situacao:
        return None
    campos = _dados_do_porto(escala, anuncio, navio)
    mudanca.campos = {**campos, **mudanca.campos, "importacao": _importacao(escala, anuncio, agora)}
    return mudanca


def _saiu_por_engano(escala: Documento, anuncio: Anuncio) -> bool:
    """O navio sumiu de uma leitura dos atracados e voltou na seguinte, no mesmo berço."""
    return (
        escala["situacao"] == SituacaoDaEscala.CONCLUIDA
        and anuncio.situacao == SituacaoDaEscala.ATRACADA
        and escala["atracacao"]["fim"] is None
        and escala.get("importacao", {}).get("recebido", {}).get("berco") == anuncio.berco
    )


def _avanco(
    escala: Documento, anuncio: Anuncio, berco: Documento | None, agora: datetime
) -> _Mudanca:
    """Leva a escala à situação do anúncio, com os horários que o porto informou."""
    mudanca = _Mudanca(agora)
    atual, nova = escala["situacao"], anuncio.situacao
    recebido = escala.get("importacao", {}).get("recebido", {})
    if nova != SituacaoDaEscala.ESPERADA:
        _informar_chegada(mudanca, escala, anuncio, recebido)
    if atual == nova == SituacaoDaEscala.ATRACADA:
        _acompanhar_no_berco(mudanca, escala, anuncio, berco, recebido)
    elif atual == nova == SituacaoDaEscala.CONCLUIDA:
        if anuncio.saiu_em and escala["atracacao"]["fim"] is None:
            mudanca.campos["atracacao.fim"] = anuncio.saiu_em
            mudanca.registrar(Evento.DESATRACACAO, anuncio.saiu_em)
    elif nova == SituacaoDaEscala.NA_FILA and atual == SituacaoDaEscala.ATRACADA:
        # Só se era o porto que o mostrava atracado, e não um operador
        if recebido.get("situacao") == atual:
            _voltar_a_fundear(mudanca, escala, anuncio)
    elif ETAPAS.index(nova) > ETAPAS.index(atual):
        if nova == SituacaoDaEscala.NA_FILA:
            _entrar_na_fila(mudanca, anuncio, berco)
        elif berco:
            _ocupar_berco(mudanca, escala, anuncio, berco)
    return mudanca


def _informar_chegada(
    mudanca: _Mudanca, escala: Documento, anuncio: Anuncio, recebido: Documento
) -> None:
    atual = escala.get("chegou_em")
    # A hora que o operador registrou prevalece
    if anuncio.chegou_em in (None, atual) or atual not in (None, recebido.get("chegou_em")):
        return
    mudanca.campos["chegou_em"] = anuncio.chegou_em
    mudanca.registrar(Evento.CHEGADA, anuncio.chegou_em, atual)


def _entrar_na_fila(mudanca: _Mudanca, anuncio: Anuncio, berco: Documento | None) -> None:
    mudanca.campos["situacao"] = SituacaoDaEscala.NA_FILA
    if anuncio.saiu_em and berco:  # já operou uma parte e espera para atracar de novo
        passagem = {**_atracacao(berco, anuncio), "fim": anuncio.saiu_em}
        mudanca.campos["atracacoes_anteriores"] = [passagem]
        mudanca.registrar(Evento.ATRACACAO, anuncio.atracou_em)
        mudanca.registrar(Evento.DESATRACACAO, anuncio.saiu_em)


def _voltar_a_fundear(mudanca: _Mudanca, escala: Documento, anuncio: Anuncio) -> None:
    saida = {**escala["atracacao"], "fim": anuncio.saiu_em}
    mudanca.campos |= {
        "situacao": SituacaoDaEscala.NA_FILA,
        "atracacoes_anteriores": [*escala.get("atracacoes_anteriores", []), saida],
    }
    mudanca.remover.append("atracacao")
    mudanca.registrar(Evento.DESATRACACAO, anuncio.saiu_em)


def _ocupar_berco(mudanca: _Mudanca, escala: Documento, anuncio: Anuncio, berco: Documento) -> None:
    """Também serve a quem já saiu, que passou pelo berço entre uma leitura e outra."""
    atracacao = escala.get("atracacao")
    if atracacao is None:
        atracacao = _atracacao(berco, anuncio)
        mudanca.registrar(Evento.ATRACACAO, anuncio.atracou_em)
    if anuncio.situacao == SituacaoDaEscala.CONCLUIDA:
        atracacao = {**atracacao, "fim": anuncio.saiu_em}
        mudanca.registrar(Evento.DESATRACACAO, anuncio.saiu_em)
    mudanca.campos |= {"situacao": anuncio.situacao, "atracacao": atracacao}


def _acompanhar_no_berco(
    mudanca: _Mudanca,
    escala: Documento,
    anuncio: Anuncio,
    berco: Documento | None,
    recebido: Documento,
) -> None:
    """Segue o porto se ele mostra o navio em outro berço ou informa outra hora de atracação."""
    atracacao = escala["atracacao"]
    inicio, informado = atracacao["inicio"], anuncio.atracou_em
    outro_berco = recebido.get("berco") not in (None, anuncio.berco)
    if berco and outro_berco and atracacao["berco_id"] != berco["_id"]:
        # Sem uma hora nova, o porto só mostrou o navio em outro berço
        em = informado if informado != inicio else None
        mudanca.campos |= {
            "atracacoes_anteriores": [
                *escala.get("atracacoes_anteriores", []),
                {**atracacao, "fim": em},
            ],
            "atracacao": {**_atracacao(berco, anuncio), "inicio": em},
        }
        mudanca.registrar(Evento.MUDANCA_DE_BERCO, em)
    elif informado not in (None, inicio) and inicio in (None, recebido.get("atracou_em")):
        mudanca.campos["atracacao.inicio"] = informado
        mudanca.registrar(Evento.ATRACACAO, informado, inicio)


def _dados_do_porto(escala: Documento, anuncio: Anuncio, navio: Documento) -> Documento:
    """Segue o porto só nos dados que ainda são os que ele tinha informado antes."""
    atual = dados_da_viagem(escala)
    anterior = escala.get("importacao", {}).get("recebido", {})
    campos: Documento = {}
    for campo, valor in _novidades(anuncio).items():
        falta = atual[campo] is None and campo != "chegada_prevista"
        if falta or (campo in anterior and atual[campo] == anterior[campo]):
            campos[campo] = {**escala["carga"], **valor} if campo == "carga" else valor
    for campo in DO_CADASTRO:
        if escala["navio"].get(campo) is None and navio.get(campo) is not None:
            campos[f"navio.{campo}"] = navio[campo]
    if escala["navio"].get("imo") is None and anuncio.imo:
        campos["navio.imo"] = anuncio.imo
    return campos


def _viagem(anuncio: Anuncio) -> Documento:
    """O que o operador também pode alterar, sem o que o porto não informou."""
    dados = {
        "chegada_prevista": anuncio.chegada_prevista,
        "calado_m": anuncio.calado_m,
        "carga": {"tipo": anuncio.tipo_carga, "volume": anuncio.volume},
    }
    return {campo: valor for campo, valor in dados.items() if valor is not None}


def _novidades(anuncio: Anuncio) -> Documento:
    """Os dados que atualizam uma escala já importada."""
    dados = _viagem(anuncio)
    # No berço, a lista de Santos traz só o que se opera ali, e não a carga da viagem toda
    if anuncio.situacao in (SituacaoDaEscala.ATRACADA, SituacaoDaEscala.CONCLUIDA):
        del dados["carga"]
    return dados


def _importacao(escala: Documento | None, anuncio: Anuncio, agora: datetime) -> Documento:
    anterior = (escala or {}).get("importacao", {})
    onde = {
        "situacao": anuncio.situacao,
        "berco": anuncio.berco,
        "chegou_em": anuncio.chegou_em,
        "atracou_em": anuncio.atracou_em,
    }
    chaves = dict.fromkeys([*anterior.get("chaves", []), *anuncio.chaves])
    return {
        # O navio publicado sem o número da viagem ganha um, que não se repete em outra visita
        "chaves": list(chaves) or [f"{anuncio.nome}/{agora:%Y-%m-%dT%H:%M}"],
        "recebido": {
            **_viagem(anuncio),
            **anterior.get("recebido", {}),
            **_novidades(anuncio),
            **{campo: valor for campo, valor in onde.items() if valor is not None},
        },
        "mercadorias": anuncio.mercadorias,
        "visto_desde": anterior.get("visto_desde", agora),
        "visto_em": agora,
    }


def _atracacao(berco: Documento, anuncio: Anuncio) -> Documento:
    return {
        "berco_id": berco["_id"],
        "berco_identificador": berco["identificador"],
        "inicio": anuncio.atracou_em,
        "operacao_inicio": None,
        "operacao_fim": None,
        "fim": None,
        "operador_id": None,
        "politica": None,
        "paradas": [],
        "prancha_minima": berco.get("pranchas_minimas", {}).get(anuncio.tipo_carga),
        "praticos": None,
        "rebocadores": None,
    }
