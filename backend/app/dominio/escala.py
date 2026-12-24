from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class TipoCarga(StrEnum):
    """Os quatro perfis de carga das estatísticas da ANTAQ."""

    CONTEINERES = "CONTEINERES"
    GRANEL_SOLIDO = "GRANEL_SOLIDO"
    GRANEL_LIQUIDO = "GRANEL_LIQUIDO"
    CARGA_GERAL = "CARGA_GERAL"

    @classmethod
    def _missing_(cls, value: object) -> "TipoCarga | None":
        """Lê os nomes antigos enquanto `scripts.importar_json` não atualiza o banco."""
        return {"GRANEL": cls.GRANEL_SOLIDO, "PETROLEO": cls.GRANEL_LIQUIDO}.get(str(value))


class SituacaoDaEscala(StrEnum):
    ESPERADA = "ESPERADA"  # anunciada, ainda não chegou ao porto
    NA_FILA = "NA_FILA"  # fundeada, à espera de berço
    ATRACADA = "ATRACADA"
    CONCLUIDA = "CONCLUIDA"
    CANCELADA = "CANCELADA"


# Contêineres em unidades por hora; as outras cargas em toneladas por hora
TAXA_POR_HORA = {
    TipoCarga.CONTEINERES: 60,
    TipoCarga.GRANEL_SOLIDO: 2000,
    TipoCarga.GRANEL_LIQUIDO: 3000,
    TipoCarga.CARGA_GERAL: 200,
}


@dataclass(frozen=True, slots=True)
class Navio:
    nome: str
    comprimento_m: float
    capacidade: float
    imo: str | None = None
    boca_m: float | None = None


def imo_valido(imo: str) -> bool:
    """Confere o último dos sete dígitos: 9074729 soma 9x7 + 0x6 + 7x5 + 4x4 + 7x3 + 2x2 = 139."""
    if len(imo) != 7 or not (imo.isascii() and imo.isdigit()):
        return False
    soma = sum(int(digito) * peso for digito, peso in zip(imo, range(7, 1, -1), strict=False))
    return soma % 10 == int(imo[-1])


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
