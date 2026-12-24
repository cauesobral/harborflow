from datetime import datetime, timedelta

import pytest

from app.dominio.operacao import MotivoDaParada, Operacao, Parada, produtividade
from tests.dominio.fabricas import CHEGADA as INICIO


def h(horas: float) -> datetime:
    return INICIO + timedelta(hours=horas)


def test_so_as_paradas_excludentes_saem_da_conta() -> None:
    operacao = Operacao(
        inicio=INICIO,
        paradas=[
            Parada(MotivoDaParada.CHUVA, h(1), h(3)),
            Parada(MotivoDaParada.EQUIPAMENTO, h(4), h(5)),
            Parada(MotivoDaParada.VENTO, h(8)),  # ainda parada
        ],
    )

    assert operacao.horas(h(10)) == 6


def test_prazo_adia_com_a_chuva() -> None:
    seca = Operacao(INICIO)
    chuva = Operacao(INICIO, paradas=[Parada(MotivoDaParada.CHUVA, h(1), h(4))])

    # 1.000 t a 2.400 t por dia pedem 10 horas de trabalho
    assert produtividade(1000, 2400, [seca], h(5)).prazo == h(10)
    assert produtividade(1000, 2400, [chuva], h(5)).prazo == h(13)
    assert not produtividade(1000, 2400, [seca], h(10)).abaixo_da_minima
    assert produtividade(1000, 2400, [seca], h(11)).abaixo_da_minima
    assert not produtividade(1000, 2400, [chuva], h(11)).abaixo_da_minima


def test_produtividade_realizada_junta_os_bercos() -> None:
    operacoes = [Operacao(INICIO, h(4)), Operacao(h(20), h(24))]

    resultado = produtividade(1000, 2400, operacoes, h(50))

    assert resultado.realizada_por_dia == pytest.approx(3000)
    assert resultado.prazo is None
    assert not resultado.abaixo_da_minima


def test_operacao_registrada_no_mesmo_minuto_nao_tem_ritmo() -> None:
    assert produtividade(1000, 2400, [Operacao(INICIO, INICIO)], h(1)).realizada_por_dia is None
