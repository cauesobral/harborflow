from collections.abc import Sequence
from datetime import timedelta

import pytest

from app.dominio.berco import Berco
from app.dominio.demurrage import Contrato
from app.dominio.escala import Escala, TipoCarga
from app.dominio.plano import Ocupacao
from app.dominio.politicas import POLITICAS, NomeDaPolitica
from app.dominio.simulacao import Cenario, NavioForaDoPlano, Situacao, simular
from tests.dominio.fabricas import escala

AGORA = escala().chegou_em + timedelta(hours=10)
B1, B2 = (
    Berco(nome, 300.0, frozenset({TipoCarga.GRANEL_SOLIDO, TipoCarga.CONTEINERES}), id=nome)
    for nome in ("B1", "B2")
)


def situacao(
    *fila: Escala,
    esperados: Sequence[Escala] = (),
    atracados: Sequence[Ocupacao] = (),
    bercos: Sequence[Berco] = (B1,),
) -> Situacao:
    politica = POLITICAS[NomeDaPolitica.ORDEM_DE_CHEGADA]
    return Situacao(atracados, fila, esperados, bercos, politica, AGORA)


def horas(numero: float) -> timedelta:
    return timedelta(hours=numero)


def atrasos(cenario: Cenario) -> dict[str | None, float]:
    return {i.depois.escala.id: i.atraso_h for i in cenario.impactos}


def test_atraso_na_fila_arrasta_os_de_tras_e_ajustar_evita() -> None:
    # Uma hora de operação e duas entre navios: entradas previstas em 0, 3 e 6 h
    simulacao = simular(situacao(escala("A"), escala("B"), escala("C")), "A", horas(3))

    assert atrasos(simulacao.mantido) == {"A": 3, "B": 3, "C": 3}
    assert (simulacao.mantido.outros_atrasados, simulacao.mantido.atraso_total_h) == (2, 9)
    # B passa à frente, e A entra quando fica pronto
    assert simulacao.ajustado is not None
    assert atrasos(simulacao.ajustado) == {"B": -3, "A": 3, "C": 0}
    assert simulacao.ajustado.outros_atrasados == 0
    assert simulacao.nova_chegada is None


def test_atraso_na_saida_leva_o_seguinte_para_outro_berco() -> None:
    atracados = [
        Ocupacao(escala("Atracado"), B1, AGORA - horas(1), AGORA + horas(1)),
        Ocupacao(escala("Vizinho"), B2, AGORA - horas(1), AGORA + horas(4)),
    ]
    porto = situacao(escala("A"), atracados=atracados, bercos=[B1, B2])
    simulacao = simular(porto, "Atracado", horas(10))

    assert atrasos(simulacao.mantido) == {"Atracado": 10, "Vizinho": 0, "A": 10}
    assert simulacao.ajustado is not None
    a = next(i for i in simulacao.ajustado.impactos if i.depois.escala.id == "A")
    assert (a.antes.berco, a.depois.berco, a.atraso_h, a.mudou) == (B1, B2, 3, True)


def test_a_espera_por_berco_absorve_o_atraso_da_chegada() -> None:
    fila = [escala("A", volume=20_000)]  # ocupa o berço por 10 horas
    esperado = escala("Esperado", horas_depois=12)
    simulacao = simular(situacao(*fila, esperados=[esperado]), "Esperado", horas(6))

    assert simulacao.nova_chegada == esperado.chegou_em + horas(6)
    assert atrasos(simulacao.mantido) == {"A": 0, "Esperado": 0}
    assert simulacao.ajustado is None


def test_demurrage_conta_o_que_o_atraso_acrescenta() -> None:
    # Os navios chegaram há 10 horas, então a estadia de 12 já está no fim
    contrato = Contrato(estadia_h=12, valor_por_dia=24_000)
    conteineres = escala("Linha regular", tipo=TipoCarga.CONTEINERES, volume=60)
    simulacao = simular(situacao(escala("A"), escala("B"), conteineres), "A", horas(6), contrato)

    # A sairia com 11 horas no porto e sai com 17; B sairia com 14 e sai com 20
    valores = {i.depois.escala.id: i.demurrage for i in simulacao.mantido.impactos}
    assert valores == {"A": 5_000, "B": 6_000, "Linha regular": None}
    assert simulacao.mantido.demurrage == 11_000


def test_quem_chega_depois_comeca_a_contar_a_estadia_depois() -> None:
    contrato = Contrato(estadia_h=0, valor_por_dia=24_000)
    porto = situacao(esperados=[escala("Esperado", horas_depois=20)])
    simulacao = simular(porto, "Esperado", horas(6), contrato)

    assert simulacao.mantido.atraso_total_h == 6
    assert simulacao.mantido.demurrage == 0


def test_o_ajuste_nao_mexe_em_quem_nao_atrasou() -> None:
    # A e B dividem o B1; D ocupa o B2 por 10 horas
    fila = [escala("A"), escala("D", volume=20_000), escala("B")]
    simulacao = simular(situacao(*fila, bercos=[B1, B2]), "A", horas(4))

    assert atrasos(simulacao.mantido) == {"A": 4, "D": 0, "B": 4}
    assert simulacao.ajustado is not None
    assert {i.depois.escala.id for i in simulacao.ajustado.impactos if i.mudou} == {"A", "B"}
    assert simulacao.ajustado.outros_atrasados == 0


def test_recusa_navio_sem_berco() -> None:
    with pytest.raises(NavioForaDoPlano):
        simular(situacao(escala("Longo", comprimento_m=350)), "Longo", horas(6))
