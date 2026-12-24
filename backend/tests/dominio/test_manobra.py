import pytest

from app.dominio.escala import Navio
from app.dominio.manobra import Manobra, manobra_minima


@pytest.mark.parametrize(
    ("comprimento_m", "arqueacao_bruta", "esperada"),
    [
        (80, 2_000, Manobra(0, 1)),
        (100, 2_001, Manobra(1, 1)),
        (200, 90_000, Manobra(1, 2)),
        (306, 90_001, Manobra(1, 3)),
        (306.1, 130_001, Manobra(2, 4)),
        (366, None, Manobra(2, None)),
        (80, None, Manobra(1, None)),
    ],
)
def test_manobra_minima(comprimento_m: float, arqueacao_bruta: float, esperada: Manobra) -> None:
    navio = Navio("N", comprimento_m, 1000.0, arqueacao_bruta=arqueacao_bruta)

    assert manobra_minima(navio) == esperada
