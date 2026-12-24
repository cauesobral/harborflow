from typing import Any

import pytest
from fastapi.testclient import TestClient
from pymongo.database import Database

from app.banco import Documento
from tests.operacao import SANTOS, atracar, ha, incluir, navio, registrar


def corrigir(cliente: TestClient, escala: str, evento: str, em: str) -> Any:
    corpo = {"ocorrido_em": em, "motivo": "Hora errada no rádio"}
    return cliente.patch(f"{SANTOS}/escalas/{escala}/eventos/{evento}", json=corpo)


def test_do_anuncio_a_saida_com_a_hora_real(operador: TestClient, bercos: list[str]) -> None:
    escala = incluir(operador, chegou_em=None, chegada_prevista=ha(-3))
    painel = operador.get(f"{SANTOS}/painel").json()
    assert [e["id"] for e in painel["esperadas"]] == [escala]
    assert painel["esperadas"][0]["proximos_eventos"] == ["CHEGADA"]
    assert painel["fila"] == []
    assert atracar(operador, escala, bercos[0]) == 409

    assert registrar(operador, escala, "CHEGADA", ocorrido_em=ha(10)).status_code == 200
    assert atracar(operador, escala, bercos[0], ocorrido_em=ha(8)) == 201
    for evento, horas in [
        ("INICIO_DA_OPERACAO", 7),
        ("FIM_DA_OPERACAO", 2),
        ("DESATRACACAO", 1),
    ]:
        resposta = registrar(operador, escala, evento, ocorrido_em=ha(horas))
        assert resposta.status_code == 200, resposta.text

    concluida = resposta.json()
    assert concluida["situacao"] == "CONCLUIDA"
    assert concluida["proximos_eventos"] == []
    assert concluida["tempos"] == pytest.approx(
        {
            "espera_para_atracar_h": 2,
            "espera_para_operar_h": 1,
            "operacao_h": 5,
            "espera_para_sair_h": 1,
            "atracado_h": 7,
            "estadia_h": 9,
        },
        abs=0.02,
    )
    assert len(concluida["registros"]) == 5


def test_evento_fora_de_hora_ou_de_ordem_e_recusado(
    operador: TestClient,
    bercos: list[str],
) -> None:
    escala = incluir(operador)

    assert registrar(operador, escala, "FIM_DA_OPERACAO").status_code == 409
    assert atracar(operador, escala, bercos[0], ocorrido_em=ha(6)) == 422
    assert atracar(operador, escala, bercos[0], ocorrido_em=ha(-1)) == 422
    assert atracar(operador, escala, bercos[0], ocorrido_em="2026-12-24T10:00:00") == 422
    assert registrar(operador, escala, "ATRACACAO").status_code == 422


def test_inclusao_exige_chegada_ou_previsao(operador: TestClient) -> None:
    corpo = navio(chegou_em=None)
    assert operador.post(f"{SANTOS}/escalas", json=corpo).status_code == 422
    corpo = navio(chegou_em=ha(-2))
    assert operador.post(f"{SANTOS}/escalas", json=corpo).status_code == 422


def test_numero_imo_e_conferido(operador: TestClient) -> None:
    dados = navio()["navio"]
    valido = incluir(operador, navio={**dados, "imo": "9074729"})
    invalido = operador.post(f"{SANTOS}/escalas", json=navio(navio={**dados, "imo": "9074728"}))

    assert operador.get(f"{SANTOS}/fila").json()[0]["id"] == valido
    assert invalido.status_code == 422


def test_correcao_guarda_o_horario_anterior(
    operador: TestClient,
    bercos: list[str],
) -> None:
    escala = incluir(operador)
    atracar(operador, escala, bercos[0], ocorrido_em=ha(3))

    assert corrigir(operador, escala, "CHEGADA", ha(2)).status_code == 422
    assert corrigir(operador, escala, "DESATRACACAO", ha(1)).status_code == 422
    corrigida = corrigir(operador, escala, "CHEGADA", ha(4)).json()

    registro = corrigida["registros"][-1]
    assert registro["evento"] == "CHEGADA"
    assert registro["corrige"] == corrigida["registros"][0]["ocorrido_em"]
    assert registro["ocorrido_em"] == corrigida["chegou_em"]
    assert registro["motivo"] == "Hora errada no rádio"


def test_dois_navios_nao_ocupam_o_berco_no_mesmo_periodo(
    operador: TestClient,
    bercos: list[str],
) -> None:
    primeiro, segundo = incluir(operador, "Primeiro"), incluir(operador, "Segundo")
    atracar(operador, primeiro, bercos[0], ocorrido_em=ha(4))
    registrar(operador, primeiro, "DESATRACACAO", ocorrido_em=ha(2))

    assert atracar(operador, segundo, bercos[0], ocorrido_em=ha(3)) == 409
    assert atracar(operador, segundo, bercos[0], ocorrido_em=ha(1)) == 201
    assert corrigir(operador, segundo, "ATRACACAO", ha(3)).status_code == 409
    assert corrigir(operador, primeiro, "DESATRACACAO", ha(0.5)).status_code == 409


def test_le_as_cargas_antigas_antes_da_atualizacao(
    operador: TestClient,
    pronto: Database[Documento],
) -> None:
    incluir(operador)
    pronto.command("collMod", "escalas", validator={})
    pronto["escalas"].update_one({}, {"$set": {"carga.tipo": "PETROLEO"}})

    assert operador.get(f"{SANTOS}/fila").json()[0]["carga"]["tipo"] == "GRANEL_LIQUIDO"
