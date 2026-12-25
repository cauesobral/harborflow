"""Práticos e rebocadores que uma manobra de atracação pede."""

from dataclasses import dataclass

from app.dominio.escala import Navio

# A partir deste comprimento, Santos e Paranaguá exigem um segundo prático
COMPRIMENTO_DE_DOIS_PRATICOS_M = 306.0
ARQUEACAO_COM_PRATICO_OBRIGATORIO = 2_000
# Tabela de Paranaguá, usada como referência nos outros portos: arqueação bruta máxima e rebocadores
REBOCADORES = ((5_000, 1), (90_000, 2), (130_000, 3))
REBOCADORES_ACIMA_DA_TABELA = 4


@dataclass(frozen=True, slots=True)
class Manobra:
    praticos: int
    rebocadores: int | None  # None quando a arqueação bruta não foi informada


def manobra_minima(navio: Navio) -> Manobra:
    arqueacao = navio.arqueacao_bruta
    if navio.comprimento_m is not None and navio.comprimento_m > COMPRIMENTO_DE_DOIS_PRATICOS_M:
        praticos = 2
    elif arqueacao is not None and arqueacao <= ARQUEACAO_COM_PRATICO_OBRIGATORIO:
        praticos = 0
    else:
        praticos = 1
    if arqueacao is None:
        return Manobra(praticos, None)
    faixas = (quantos for limite, quantos in REBOCADORES if arqueacao <= limite)
    return Manobra(praticos, next(faixas, REBOCADORES_ACIMA_DA_TABELA))
