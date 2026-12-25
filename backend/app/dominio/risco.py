from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import IntEnum, StrEnum
from typing import ClassVar

from app.dominio.escala import Escala, TipoCarga

FOLGA_MINIMA_SOB_QUILHA = 0.10  # fração do calado
# A chuva estraga a carga exposta. Contêineres e granel líquido seguem operando
CARGAS_PARADAS_PELA_CHUVA = frozenset({TipoCarga.GRANEL_SOLIDO})


class NivelDeImpacto(IntEnum):
    BAIXO = 1
    MEDIO = 2
    ALTO = 3


class Fonte(StrEnum):
    CLIMA = "CLIMA"
    MARE = "MARE"


class StatusDeRisco(StrEnum):
    NORMAL = "NORMAL"
    ATENCAO = "ATENCAO"
    RISCO_ALTO = "RISCO_ALTO"
    NAO_AVALIADO = "NAO_AVALIADO"


@dataclass(frozen=True, slots=True)
class LimitesDeAlerta:
    """Limites configurados por porto. O vento impede atracar; a chuva para a operação."""

    vento_critico_ms: float
    chuva_critica_mm: float
    mare_minima_m: float


class EventoDeRisco(ABC):
    fonte: ClassVar[Fonte]

    @property
    @abstractmethod
    def nivel(self) -> NivelDeImpacto: ...

    @abstractmethod
    def bloqueia(self, escala: Escala) -> bool: ...


@dataclass(frozen=True)
class CondicaoClimatica(EventoDeRisco):
    fonte: ClassVar[Fonte] = Fonte.CLIMA

    vento_ms: float
    chuva_mm: float
    limites: LimitesDeAlerta

    @property
    def nivel(self) -> NivelDeImpacto:
        if self.vento_ms >= self.limites.vento_critico_ms:
            return NivelDeImpacto.ALTO
        if self.vento_ms > 5 or self.chuva_mm >= self.limites.chuva_critica_mm:
            return NivelDeImpacto.MEDIO
        return NivelDeImpacto.BAIXO

    @property
    def cargas_paradas(self) -> frozenset[TipoCarga]:
        """Cargas que não podem ser operadas com a chuva de agora."""
        if self.chuva_mm >= self.limites.chuva_critica_mm:
            return CARGAS_PARADAS_PELA_CHUVA
        return frozenset()

    def bloqueia(self, escala: Escala) -> bool:
        return self.nivel >= NivelDeImpacto.ALTO


@dataclass(frozen=True)
class JanelaDeMare(EventoDeRisco):
    """Maré de um horário.

    O bloqueio depende só da folga sob a quilha; a maré mínima do porto muda apenas o alerta.
    """

    fonte: ClassVar[Fonte] = Fonte.MARE

    altura_m: float
    profundidade_canal_m: float
    limites: LimitesDeAlerta

    @property
    def nivel(self) -> NivelDeImpacto:
        if self.altura_m < self.limites.mare_minima_m or self.altura_m <= 0.3:
            return NivelDeImpacto.ALTO
        if self.altura_m <= 0.6:
            return NivelDeImpacto.MEDIO
        return NivelDeImpacto.BAIXO

    @property
    def profundidade_disponivel_m(self) -> float:
        return self.profundidade_canal_m + self.altura_m

    @property
    def calado_maximo_m(self) -> float:
        """Maior calado que passa agora com a folga mínima."""
        return self.profundidade_disponivel_m / (1 + FOLGA_MINIMA_SOB_QUILHA)

    def bloqueia(self, escala: Escala) -> bool:
        if escala.calado_m is None:  # não dá para avaliar; o navio fica como "a completar"
            return False
        folga_m = self.profundidade_disponivel_m - escala.calado_m
        return folga_m < escala.calado_m * FOLGA_MINIMA_SOB_QUILHA


@dataclass(frozen=True, slots=True)
class CondicoesDoPorto:
    """Clima e maré do momento. `None` significa que a consulta não trouxe o dado."""

    clima: CondicaoClimatica | None
    mare: JanelaDeMare | None

    @property
    def eventos(self) -> list[EventoDeRisco]:
        return [evento for evento in (self.clima, self.mare) if evento is not None]

    def bloqueios(self, escala: Escala) -> list[EventoDeRisco]:
        return [evento for evento in self.eventos if evento.bloqueia(escala)]

    def status(self, escala: Escala) -> StatusDeRisco:
        if self.bloqueios(escala):
            return StatusDeRisco.RISCO_ALTO
        if self.clima is None or self.mare is None or escala.calado_m is None:
            return StatusDeRisco.NAO_AVALIADO
        if any(evento.nivel >= NivelDeImpacto.MEDIO for evento in self.eventos):
            return StatusDeRisco.ATENCAO
        return StatusDeRisco.NORMAL
