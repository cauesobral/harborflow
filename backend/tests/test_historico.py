from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pymongo.database import Database

from app.banco import Documento
from tests.operacao import SANTOS, atracar, ha, incluir, registrar


def nomes(cliente: TestClient, **filtros: Any) -> list[str]:
    resposta = cliente.get(f"{SANTOS}/historico", params=filtros)
    assert resposta.status_code == 200, resposta.text
    return [escala["navio"]["nome"] for escala in resposta.json()["escalas"]]


@pytest.fixture
def movimento(operador: TestClient, bercos: list[str]) -> list[str]:
    """Um navio em cada situação; o Aurora já saiu e o Boreal está no berço."""
    b2, b10 = bercos
    aurora = incluir(operador, "Aurora", chegou_em=ha(50))
    assert atracar(operador, aurora, b2, ocorrido_em=ha(40)) == 201
    for evento, horas in (
        ("INICIO_DA_OPERACAO", 39),
        ("FIM_DA_OPERACAO", 31),
        ("DESATRACACAO", 30),
    ):
        assert registrar(operador, aurora, evento, ocorrido_em=ha(horas)).status_code == 200
    boreal = incluir(operador, "Boreal", "GRANEL_LIQUIDO", chegou_em=ha(20))
    assert atracar(operador, boreal, b10) == 201
    incluir(operador, "Cometa", "CONTEINERES", chegou_em=ha(10))
    desistente = incluir(operador, "Delta", chegou_em=ha(5))
    operador.patch(f"{SANTOS}/escalas/{desistente}", json={"situacao": "CANCELADA"})
    incluir(operador, "Esperado", chegou_em=None, chegada_prevista=ha(-24))
    return bercos


def test_traz_quem_ja_chegou_do_mais_recente_ao_mais_antigo(
    operador: TestClient, movimento: list[str]
) -> None:
    assert nomes(operador) == ["Delta", "Cometa", "Boreal", "Aurora"]


def test_filtros_aceitam_varios_valores_e_se_combinam(
    operador: TestClient, movimento: list[str]
) -> None:
    b2, b10 = movimento
    assert nomes(operador, situacao=["ATRACADA", "CONCLUIDA"]) == ["Boreal", "Aurora"]
    assert nomes(operador, navio=["Aurora", "Delta"]) == ["Delta", "Aurora"]
    assert nomes(operador, carga=["CONTEINERES", "GRANEL_LIQUIDO"]) == ["Cometa", "Boreal"]
    assert nomes(operador, berco=[b2, b10]) == ["Boreal", "Aurora"]
    assert nomes(operador, berco=[b2, b10], situacao="CONCLUIDA") == ["Aurora"]
    assert nomes(operador, navio="Inexistente") == []


def test_periodo_da_chegada_nao_inclui_o_fim(operador: TestClient, movimento: list[str]) -> None:
    chegada = operador.get(f"{SANTOS}/historico", params={"navio": "Boreal"}).json()
    boreal = chegada["escalas"][0]["chegou_em"]
    assert nomes(operador, de=boreal) == ["Delta", "Cometa", "Boreal"]
    assert nomes(operador, ate=boreal) == ["Aurora"]
    assert nomes(operador, de=ha(25), ate=ha(8)) == ["Cometa", "Boreal"]


def test_berco_de_passagem_tambem_conta(
    operador: TestClient, pronto: Database[Documento], bercos: list[str]
) -> None:
    b2, b10 = bercos
    pronto["bercos"].update_many({}, {"$set": {"tipos_carga": ["GRANEL_SOLIDO"]}})
    escala = incluir(operador)
    assert atracar(operador, escala, b2, ocorrido_em=ha(3)) == 201
    corpo = {"berco_id": b10, "motivo": "Teste", "ocorrido_em": ha(2)}
    assert operador.post(f"{SANTOS}/escalas/{escala}/mudanca-de-berco", json=corpo).is_success
    assert nomes(operador, berco=b2) == nomes(operador, berco=b10) == ["Aurora"]


def test_total_conta_todas_as_paginas(operador: TestClient, movimento: list[str]) -> None:
    pagina = operador.get(f"{SANTOS}/historico", params={"pagina": 2, "limite": 3}).json()
    assert pagina["total"] == 4
    assert [escala["navio"]["nome"] for escala in pagina["escalas"]] == ["Aurora"]


def test_opcoes_dos_filtros(operador: TestClient, movimento: list[str]) -> None:
    opcoes = operador.get(f"{SANTOS}/historico/opcoes").json()
    assert opcoes["navios"] == ["Aurora", "Boreal", "Cometa", "Delta"]
    assert {berco["id"] for berco in opcoes["bercos"]} == set(movimento)
    assert {berco["identificador"] for berco in opcoes["bercos"]} == {"B2", "B10"}


@pytest.mark.parametrize(
    "filtro",
    [
        {"situacao": "ESPERADA"},
        {"carga": "BANANAS"},
        {"berco": "b2"},
        {"de": datetime.now(UTC).replace(tzinfo=None).isoformat()},
        {"cor": "azul"},
    ],
)
def test_filtro_invalido(operador: TestClient, filtro: dict[str, str]) -> None:
    assert operador.get(f"{SANTOS}/historico", params=filtro).status_code == 422


def test_historico_de_outro_porto_e_barrado(operador: TestClient) -> None:
    for caminho in ("historico", "historico/opcoes"):
        assert operador.get(f"/api/v1/portos/paranagua/{caminho}").status_code == 403
