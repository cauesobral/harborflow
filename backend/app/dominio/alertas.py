"""Alertas: o que ainda dá tempo de resolver antes de o navio chegar. Nada é gravado."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from itertools import pairwise

from app.dominio.escala import Escala
from app.dominio.plano import Ocupacao, planejar
from app.dominio.risco import JanelaDeMare
from app.dominio.simulacao import Situacao, arrastados

# Mais longe que isto, as previsões ainda mudam muito, e o aviso seria ruído
ANTECEDENCIA = timedelta(hours=48)
ESPERA_TOLERADA = timedelta(hours=2)
MUDANCA_RELEVANTE = timedelta(hours=3)
# Depois disso, a mudança já é conhecida
VALIDADE_DA_MUDANCA = timedelta(hours=24)


class LimiteDeCalado(StrEnum):
    BERCO = "BERCO"  # nenhum berço que serve ao navio tem profundidade
    CANAL = "CANAL"  # a maré da hora da chegada não dá a folga sob a quilha


@dataclass(frozen=True, slots=True)
class ConflitoDeBerco:
    """O primeiro navio a encontrar o berço ocupado, no plano atual."""

    ocupante: Ocupacao
    chegando: Ocupacao

    @property
    def espera(self) -> timedelta:
        return self.chegando.inicio - self.chegando.escala.chegou_em


@dataclass(frozen=True, slots=True)
class CaladoAcimaDoLimite:
    escala: Escala
    limitado_por: LimiteDeCalado
    maximo_m: float  # na chegada ou, se não há hora em que passe, na maré mais alta da previsão
    passa_em: datetime | None = None  # próxima hora com maré suficiente, se a previsão alcança


@dataclass(frozen=True, slots=True)
class PrevisaoAnterior:
    """A chegada prevista antes da mudança, e quando ela mudou."""

    chegada: datetime
    mudou_em: datetime


@dataclass(frozen=True, slots=True)
class MudancaNaChegada:
    escala: Escala
    de: datetime
    para: datetime
    aplicada: bool  # falso quando só o porto informa a nova data, e a do operador foi mantida
    arrastados: int  # outros navios que saem mais tarde por causa dela


def conflitos_de_berco(situacao: Situacao) -> list[ConflitoDeBerco]:
    """No máximo um por berço, para que uma fila longa não vire uma enxurrada de avisos."""
    plano = planejar(situacao.navios, situacao.bercos, situacao.livre_em, situacao.agora)
    ocupacoes = [*situacao.atracados, *plano.ocupacoes]
    esperados = {escala.id for escala in situacao.esperados}
    conflitos = []
    for berco in situacao.bercos:
        no_berco = [ocupacao for ocupacao in ocupacoes if ocupacao.berco.id == berco.id]
        for ocupante, chegando in pairwise(no_berco):
            conflito = ConflitoDeBerco(ocupante, chegando)
            if (
                chegando.escala.id in esperados
                and _chega_em_breve(chegando.escala, situacao.agora)
                and conflito.espera > ESPERA_TOLERADA
            ):
                conflitos.append(conflito)
                break
    return sorted(conflitos, key=lambda c: c.chegando.escala.chegou_em)


def calados_acima_do_limite(
    situacao: Situacao, mares: Mapping[datetime, JanelaDeMare]
) -> list[CaladoAcimaDoLimite]:
    """Confere a fila e quem chega em breve. `mares` traz a previsão de cada hora cheia.

    O canal só é avaliado se houver previsão para a hora em que o navio chega. Quem já está na
    fila e só espera a maré subir não gera alerta: o painel mostra isso, e o tempo resolve.
    """
    proximos = [e for e in situacao.esperados if e.chegou_em - situacao.agora <= ANTECEDENCIA]
    alertas = []
    for escala in [*situacao.fila, *proximos]:
        if escala.calado_m is None:
            continue
        maximo_m = _limite_dos_bercos(escala, situacao)
        if maximo_m is not None:
            alertas.append(CaladoAcimaDoLimite(escala, LimiteDeCalado.BERCO, maximo_m))
            continue
        chegada = max(escala.chegou_em, situacao.agora)
        hora = chegada.replace(minute=0, second=0, microsecond=0)
        mare = mares.get(hora)
        if mare and mare.bloqueia(escala):
            passa_em = min(
                (h for h in mares if h > hora and not mares[h].bloqueia(escala)), default=None
            )
            if passa_em and escala.chegou_em <= situacao.agora:
                continue
            maximo_m = (
                mare.calado_maximo_m
                if passa_em
                else max(m.calado_maximo_m for h, m in mares.items() if h >= hora)
            )
            alertas.append(CaladoAcimaDoLimite(escala, LimiteDeCalado.CANAL, maximo_m, passa_em))
    return sorted(alertas, key=lambda a: a.escala.chegou_em)


def _limite_dos_bercos(escala: Escala, situacao: Situacao) -> float | None:
    """O maior calado aceito nos berços que servem ao navio, se nenhum deles aceitar o dele."""
    servem = [b for b in situacao.bercos if not b.em_manutencao and b.serve_para(escala)]
    if any(berco.comporta(escala) for berco in servem):
        return None
    return max((b.calado_max_m for b in servem if b.calado_max_m is not None), default=None)


def mudanca_na_chegada(
    situacao: Situacao,
    escala: Escala,
    anterior: PrevisaoAnterior | None,
    informada: datetime | None,
) -> MudancaNaChegada | None:
    """O alerta de um navio esperado, se a chegada dele mudou o bastante para importar.

    `informada` é a data que o porto dá, quando difere da que o operador manteve. Essa diferença
    vem antes de uma mudança já aplicada, porque depende de alguém decidir.
    """
    if informada and _relevante(escala.chegou_em, informada, situacao.agora):
        de, para, aplicada = escala.chegou_em, informada, False
    elif (
        anterior
        and situacao.agora - anterior.mudou_em <= VALIDADE_DA_MUDANCA
        and _relevante(anterior.chegada, escala.chegou_em, situacao.agora)
    ):
        de, para, aplicada = anterior.chegada, escala.chegou_em, True
    else:
        return None
    return MudancaNaChegada(escala, de, para, aplicada, arrastados(situacao, escala.id, de, para))


def previsao_anterior(
    guardada: PrevisaoAnterior | None, chegada: datetime, agora: datetime
) -> PrevisaoAnterior:
    """O que guardar quando a chegada prevista deixa de ser `chegada`.

    Várias mudanças pequenas em seguida contam a partir da primeira, para que se somem.
    """
    if guardada and agora - guardada.mudou_em <= VALIDADE_DA_MUDANCA:
        chegada = guardada.chegada
    return PrevisaoAnterior(chegada, agora)


def _chega_em_breve(escala: Escala, agora: datetime) -> bool:
    """Quem passou da hora prevista fica de fora: não se sabe mais quando chega."""
    return agora < escala.chegou_em <= agora + ANTECEDENCIA


def _relevante(de: datetime, para: datetime, agora: datetime) -> bool:
    return abs(para - de) >= MUDANCA_RELEVANTE and min(de, para) <= agora + ANTECEDENCIA
