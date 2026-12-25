from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from app.dominio.alertas import (
    LimiteDeCalado,
    PrevisaoAnterior,
    calados_acima_do_limite,
    conflitos_de_berco,
    mudanca_na_chegada,
    previsao_anterior,
)
from app.dominio.plano import Ocupacao
from app.dominio.risco import JanelaDeMare, LimitesDeAlerta
from tests.dominio.fabricas import escala
from tests.dominio.test_simulacao import AGORA, B1, B2, horas, situacao

LIMITES = LimitesDeAlerta(vento_critico_ms=15.0, chuva_critica_mm=0.5, mare_minima_m=1.0)
# Nas fábricas, a chegada é 10 h antes de AGORA
AGORA_H = 10


def mare(altura_m: float) -> JanelaDeMare:
    return JanelaDeMare(altura_m, profundidade_canal_m=15.0, limites=LIMITES)


def em(numero: float) -> datetime:
    return AGORA + horas(numero)


def atracado(sai_em: float) -> Ocupacao:
    return Ocupacao(escala("Atracado"), B1, AGORA, em(sai_em))


def test_conflito_so_do_primeiro_navio_de_cada_berco() -> None:
    primeiro = escala("Primeiro", horas_depois=AGORA_H + 5)
    segundo = escala("Segundo", horas_depois=AGORA_H + 6)

    [conflito] = conflitos_de_berco(
        situacao(esperados=[primeiro, segundo], atracados=[atracado(sai_em=20)])
    )

    assert conflito.chegando.escala == primeiro
    assert conflito.ocupante.escala.id == "Atracado"
    # Sai em 20 h, mais 2 h de intervalo, menos as 5 h da chegada
    assert conflito.espera == horas(17)


@pytest.mark.parametrize(
    ("chega_em", "sai_em"),
    [
        (5, 5),  # só o intervalo entre navios
        (49, 80),  # longe demais para avisar
        (0, 20),  # passou da hora prevista e ainda não chegou
    ],
)
def test_sem_conflito(chega_em: int, sai_em: float) -> None:
    esperado = escala("Esperado", horas_depois=AGORA_H + chega_em)

    porto = situacao(esperados=[esperado], atracados=[atracado(sai_em)])

    assert conflitos_de_berco(porto) == []


def test_quem_ja_esta_na_fila_nao_gera_conflito() -> None:
    assert conflitos_de_berco(situacao(escala("Na fila"), atracados=[atracado(20)])) == []


def test_calado_acima_do_limite_de_todos_os_bercos() -> None:
    rasos = [replace(B1, calado_max_m=11.0), replace(B2, calado_max_m=11.5)]
    fundo = escala("Fundo", calado_m=12.0)

    [alerta] = calados_acima_do_limite(situacao(fundo, bercos=rasos), {})

    assert (alerta.limitado_por, alerta.maximo_m) == (LimiteDeCalado.BERCO, 11.5)
    # Um berço fundo resolve, mas não se estiver em manutenção
    assert calados_acima_do_limite(situacao(fundo, bercos=[*rasos, B1]), {}) == []
    parado = replace(B1, em_manutencao=True)
    assert len(calados_acima_do_limite(situacao(fundo, bercos=[*rasos, parado]), {})) == 1


def test_calado_confere_a_mare_da_chegada_e_acha_a_proxima_janela() -> None:
    # 14 m de calado pedem 15,4 m de água: 0,4 m de maré
    mares = {em(0): mare(1.0), em(1): mare(0.1), em(2): mare(0.2), em(3): mare(0.6)}
    chega_na_baixa = escala("Baixa", calado_m=14.0, horas_depois=AGORA_H + 1)
    no_porto = escala("No porto", calado_m=14.0)

    [alerta] = calados_acima_do_limite(situacao(no_porto, esperados=[chega_na_baixa]), mares)

    assert alerta.escala == chega_na_baixa
    assert (alerta.limitado_por, alerta.passa_em) == (LimiteDeCalado.CANAL, em(3))
    assert calados_acima_do_limite(situacao(no_porto), {em(0): mare(0.1), em(1): mare(1.0)}) == []
    del mares[em(3)]
    [alerta] = calados_acima_do_limite(situacao(esperados=[chega_na_baixa]), mares)
    assert alerta.passa_em is None
    assert alerta.maximo_m == mares[em(2)].calado_maximo_m  # a mais alta que resta


def test_sem_previsao_de_mare_o_canal_nao_e_avaliado() -> None:
    assert calados_acima_do_limite(situacao(escala(calado_m=20.0)), {}) == []


def test_mudanca_na_chegada_conta_os_navios_arrastados() -> None:
    mudou = escala("Mudou", horas_depois=AGORA_H + 9)
    seguinte = escala("Seguinte", horas_depois=AGORA_H + 5)
    anterior = PrevisaoAnterior(chegada=em(4), mudou_em=AGORA)

    alerta = mudanca_na_chegada(situacao(esperados=[seguinte, mudou]), mudou, anterior, None)

    assert alerta is not None
    assert (alerta.de, alerta.para, alerta.aplicada) == (em(4), em(9), True)
    assert alerta.arrastados == 1


def test_chegada_antecipada_nao_arrasta_ninguem() -> None:
    mudou = escala("Mudou", horas_depois=AGORA_H + 4)
    anterior = PrevisaoAnterior(chegada=em(9), mudou_em=AGORA)

    alerta = mudanca_na_chegada(situacao(esperados=[mudou]), mudou, anterior, None)

    assert alerta is not None
    assert alerta.arrastados == 0


def test_a_data_do_porto_vem_antes_da_mudanca_ja_aplicada() -> None:
    mudou = escala("Mudou", horas_depois=AGORA_H + 9)
    anterior = PrevisaoAnterior(chegada=em(4), mudou_em=AGORA)

    alerta = mudanca_na_chegada(situacao(esperados=[mudou]), mudou, anterior, em(20))

    assert alerta is not None
    assert (alerta.de, alerta.para, alerta.aplicada) == (em(9), em(20), False)


@pytest.mark.parametrize(
    ("de", "para", "mudou_ha"),
    [
        (10, 12, 0),  # pequena
        (60, 70, 0),  # distante
        (10, 20, 25),  # antiga
    ],
)
def test_mudancas_que_nao_viram_alerta(de: float, para: int, mudou_ha: float) -> None:
    mudou = escala("Mudou", horas_depois=AGORA_H + para)
    anterior = PrevisaoAnterior(em(de), AGORA - horas(mudou_ha))

    assert mudanca_na_chegada(situacao(esperados=[mudou]), mudou, anterior, None) is None


def test_mudancas_seguidas_se_somam() -> None:
    primeira = previsao_anterior(None, em(10), AGORA)
    segunda = previsao_anterior(primeira, em(12), AGORA + horas(1))
    assert segunda == PrevisaoAnterior(em(10), AGORA + horas(1))

    dias_depois = AGORA + timedelta(days=3)
    assert previsao_anterior(segunda, em(14), dias_depois).chegada == em(14)
