from datetime import timedelta

import pytest

from app.dominio.demurrage import Contrato, tem_estadia
from app.dominio.escala import TipoCarga
from tests.dominio.fabricas import CHEGADA


@pytest.mark.parametrize(
    ("horas_no_porto", "valor"),
    [(48, 0), (72, 0), (78, 5_000), (96, 20_000)],
)
def test_cobra_em_proporcao_o_que_passa_da_estadia(horas_no_porto: int, valor: float) -> None:
    contrato = Contrato(estadia_h=72, valor_por_dia=20_000)

    assert contrato.demurrage(CHEGADA, CHEGADA + timedelta(hours=horas_no_porto)) == valor


def test_porta_conteineres_nao_tem_estadia() -> None:
    assert not tem_estadia(TipoCarga.CONTEINERES)
    assert tem_estadia(TipoCarga.GRANEL_LIQUIDO)
