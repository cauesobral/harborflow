"""Paradas e produtividade da operação de carga e descarga."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum


class MotivoDaParada(StrEnum):
    CHUVA = "CHUVA"
    VENTO = "VENTO"
    INFRAESTRUTURA_DO_PORTO = "INFRAESTRUTURA_DO_PORTO"
    EQUIPAMENTO = "EQUIPAMENTO"
    FALTA_DE_CARGA = "FALTA_DE_CARGA"
    OUTRO = "OUTRO"


# "Horas excludentes" das normas: o terminal não responde por elas, e a produtividade as desconta
EXCLUDENTES = frozenset(
    {MotivoDaParada.CHUVA, MotivoDaParada.VENTO, MotivoDaParada.INFRAESTRUTURA_DO_PORTO}
)


@dataclass(frozen=True, slots=True)
class Parada:
    motivo: MotivoDaParada
    inicio: datetime
    fim: datetime | None = None  # None enquanto a operação está parada


@dataclass(frozen=True, slots=True)
class Operacao:
    """Trabalho em um berço, do início ao fim da carga ou descarga."""

    inicio: datetime
    fim: datetime | None = None
    paradas: Sequence[Parada] = ()

    def horas(self, agora: datetime) -> float:
        """Tempo que conta para a produtividade, sem as horas excludentes."""
        excluidas = (
            _horas(parada.inicio, parada.fim or agora)
            for parada in self.paradas
            if parada.motivo in EXCLUDENTES
        )
        return max(_horas(self.inicio, self.fim or agora) - sum(excluidas), 0.0)


@dataclass(frozen=True, slots=True)
class Produtividade:
    """Compara o ritmo da operação com a prancha mínima do berço, por dia de 24 horas."""

    minima_por_dia: float
    realizada_por_dia: float | None  # None até a operação terminar
    prazo: datetime | None  # até quando terminar para cumprir a mínima; as paradas o adiam
    abaixo_da_minima: bool


def produtividade(
    volume: float, minima_por_dia: float, operacoes: Iterable[Operacao], agora: datetime
) -> Produtividade:
    operacoes = list(operacoes)
    trabalhadas = sum(operacao.horas(agora) for operacao in operacoes)
    permitidas = volume / minima_por_dia * 24
    terminou = all(operacao.fim for operacao in operacoes)
    return Produtividade(
        minima_por_dia=minima_por_dia,
        realizada_por_dia=volume / trabalhadas * 24 if terminou and trabalhadas else None,
        prazo=None if terminou else agora + timedelta(hours=permitidas - trabalhadas),
        abaixo_da_minima=trabalhadas > permitidas,
    )


def _horas(inicio: datetime, fim: datetime) -> float:
    return max((fim - inicio) / timedelta(hours=1), 0.0)
