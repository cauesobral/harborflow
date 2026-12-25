from datetime import UTC, datetime, timedelta

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo.database import Database

from app.banco import Documento
from tests.conftest import OpenMeteoFalsa, entrar
from tests.operacao import SANTOS, atracar, ha, incluir

ALERTAS = f"{SANTOS}/alertas"


def ver(cliente: TestClient) -> Documento:
    resposta = cliente.get(ALERTAS)
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


def esperado(cliente: TestClient, nome: str, daqui_a: float, **campos: object) -> str:
    return incluir(cliente, nome, chegou_em=None, chegada_prevista=ha(-daqui_a), **campos)


def mudar_chegada(cliente: TestClient, escala_id: str, daqui_a: float) -> None:
    corpo = {"chegada_prevista": ha(-daqui_a)}
    assert cliente.patch(f"{SANTOS}/escalas/{escala_id}", json=corpo).status_code == 200


def test_conflito_de_berco(operador: TestClient, bercos: list[str]) -> None:
    longa = {"tipo": "GRANEL_SOLIDO", "volume": 40_000.0, "origem": "", "destino": ""}
    atracar(operador, incluir(operador, "Atracado", carga=longa), bercos[0])
    chegando = esperado(operador, "Chegando", 10)

    [conflito] = ver(operador)["conflitos"]

    assert conflito["id"] == f"conflito:{bercos[0]}:{chegando}"
    assert (conflito["berco"], conflito["navio"], conflito["ocupante"]) == (
        "B2",
        "Chegando",
        "Atracado",
    )
    # 20 h de operação, mais 2 h entre navios, menos as 10 h até a chegada
    assert conflito["espera_h"] == pytest.approx(12, abs=0.1)


def test_calado_acima_da_mare(
    operador: TestClient, open_meteo: OpenMeteoFalsa, bercos: list[str]
) -> None:
    open_meteo.mare_m = -0.5
    incluir(operador, "Fundo", calado_m=14.0)
    esperado(operador, "Fundo distante", 40, calado_m=14.0)  # a previsão não alcança

    [calado] = ver(operador)["calados"]

    assert (calado["navio"], calado["limitado_por"]) == ("Fundo", "CANAL")
    assert calado["maximo_m"] == pytest.approx((15 - 0.5 + 0.78) / 1.1)
    assert calado["passa_em"] is None


def test_mudanca_na_chegada_some_ao_voltar_atras(operador: TestClient, bercos: list[str]) -> None:
    escala = esperado(operador, "Atrasado", 10)
    assert ver(operador)["chegadas"] == []

    mudar_chegada(operador, escala, 20)
    [chegada] = ver(operador)["chegadas"]
    assert (chegada["navio"], chegada["aplicada"], chegada["arrastados"]) == ("Atrasado", True, 0)
    de, para = (datetime.fromisoformat(chegada[campo]) for campo in ("de", "para"))
    assert para - de == pytest.approx(timedelta(hours=10), abs=timedelta(minutes=1))

    mudar_chegada(operador, escala, 10)
    assert ver(operador)["chegadas"] == []


def test_outra_alteracao_nao_conta_como_mudanca(
    operador: TestClient, pronto: Database[Documento]
) -> None:
    escala = esperado(operador, "Aurora", 10)
    operador.patch(f"{SANTOS}/escalas/{escala}", json={"calado_m": 11.0})

    assert "previsao_anterior" not in pronto["escalas"].find_one({"_id": ObjectId(escala)})


def test_todos_os_perfis_veem_os_alertas(visitante: TestClient) -> None:
    assert ver(visitante) == {"conflitos": [], "calados": [], "chegadas": []}


def test_operador_nao_ve_os_de_outro_porto(cliente: TestClient) -> None:
    entrar(cliente, "marina")
    assert cliente.get("/api/v1/portos/paranagua/alertas").status_code == 403


def test_muitos_navios_nao_viram_uma_enxurrada(
    operador: TestClient, pronto: Database[Documento], bercos: list[str]
) -> None:
    agora = datetime.now(UTC)
    pronto["escalas"].insert_many(
        {
            "porto_id": "santos",
            "navio": {"nome": f"Navio {i}", "comprimento_m": 200.0, "capacidade": 9000.0},
            "carga": {"tipo": "GRANEL_SOLIDO", "volume": 9000.0, "origem": "", "destino": ""},
            "calado_m": 12.0,
            "anuencias": [],
            "chegada_prevista": agora + timedelta(minutes=20 * i + 5),
            "situacao": "ESPERADA",
        }
        for i in range(120)
    )

    alertas = ver(operador)

    assert len(alertas["conflitos"]) == 1  # só um berço aceita a carga
    assert alertas["calados"] == alertas["chegadas"] == []
