from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class TipoCarga(StrEnum):
    CONTEINERES = "CONTEINERES"
    GRANEL = "GRANEL"
    PETROLEO = "PETROLEO"


class SituacaoDaEscala(StrEnum):
    NA_FILA = "NA_FILA"
    ATRACADA = "ATRACADA"
    CONCLUIDA = "CONCLUIDA"
    CANCELADA = "CANCELADA"


# Contêineres em unidades por hora; granel e petróleo em toneladas por hora
TAXA_POR_HORA = {
    TipoCarga.CONTEINERES: 60,
    TipoCarga.GRANEL: 2000,
    TipoCarga.PETROLEO: 3000,
}


@dataclass(frozen=True, slots=True)
class Navio:
    nome: str
    comprimento_m: float
    capacidade: float


@dataclass(frozen=True, slots=True)
class Carga:
    tipo: TipoCarga
    volume: float
    origem: str
    destino: str


@dataclass(frozen=True, slots=True)
class Escala:
    """Passagem de um navio por um porto. O calado é o desta viagem, com a carga atual."""

    navio: Navio
    carga: Carga
    calado_m: float
    chegou_em: datetime
    id: str | None = None

    @property
    def tempo_estimado_h(self) -> float:
        return self.carga.volume / TAXA_POR_HORA[self.carga.tipo]
