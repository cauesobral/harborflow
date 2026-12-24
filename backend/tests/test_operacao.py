from concurrent.futures import ThreadPoolExecutor

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo.database import Database

from app.banco import Documento
from tests.operacao import SANTOS, atracar, incluir, registrar


def test_operador_so_acessa_o_proprio_porto(operador: TestClient) -> None:
    assert operador.get(f"{SANTOS}/painel").status_code == 200
    for porto in ("rio", "atlantida"):
        assert operador.get(f"/api/v1/portos/{porto}/painel").status_code == 403
        assert operador.post(f"/api/v1/portos/{porto}/escalas").status_code == 403
    assert [p["id"] for p in operador.get("/api/v1/portos").json()] == ["santos"]


def test_administrador_acessa_todos_os_portos(admin: TestClient) -> None:
    assert len(admin.get("/api/v1/portos").json()) == 4
    assert admin.get("/api/v1/portos/rio/painel").status_code == 200
    assert admin.get("/api/v1/portos/atlantida/painel").status_code == 404


def test_operacao_exige_login(cliente: TestClient) -> None:
    assert cliente.get(f"{SANTOS}/painel").status_code == 401
    assert cliente.get("/api/v1/portos").status_code == 401


def test_da_chegada_ao_historico(operador: TestClient, bercos: list[str]) -> None:
    escala = incluir(operador)
    sugestao = operador.get(f"{SANTOS}/painel").json()["sugestao"]
    assert (sugestao["escala_id"], sugestao["berco_id"]) == (escala, bercos[0])

    corpo = {campo: sugestao[campo] for campo in ("escala_id", "berco_id", "politica")}
    atracada = operador.post(f"{SANTOS}/atracacoes", json=corpo).json()
    assert atracada["situacao"] == "ATRACADA"
    assert atracada["atracacao"]["politica"] == "ORDEM_DE_CHEGADA"

    painel = operador.get(f"{SANTOS}/painel").json()
    assert painel["fila"] == []
    assert painel["bercos"][0]["escala"]["id"] == escala
    assert painel["sugestao"] is None

    for evento in ("INICIO_DA_OPERACAO", "FIM_DA_OPERACAO", "DESATRACACAO"):
        assert registrar(operador, escala, evento).status_code == 200
    assert [e["id"] for e in operador.get(f"{SANTOS}/historico").json()] == [escala]
    assert registrar(operador, escala, "DESATRACACAO").status_code == 409


def test_berco_recebe_um_navio_por_vez(operador: TestClient, bercos: list[str]) -> None:
    escalas = [incluir(operador, f"N{i}") for i in range(12)]

    with ThreadPoolExecutor(12) as executor:
        status = list(executor.map(lambda e: atracar(operador, e, bercos[0]), escalas))

    assert sorted(status) == [201] + [409] * 11
    assert len(operador.get(f"{SANTOS}/fila").json()) == 11


def test_navio_ocupa_um_berco_so(
    operador: TestClient, pronto: Database[Documento], bercos: list[str]
) -> None:
    pronto["bercos"].update_many({}, {"$set": {"tipos_carga": ["GRANEL_SOLIDO"]}})
    escala = incluir(operador)

    with ThreadPoolExecutor(10) as executor:
        status = list(executor.map(lambda i: atracar(operador, escala, bercos[i % 2]), range(10)))

    assert sorted(status) == [201] + [409] * 9


def test_atracacao_recusada(
    operador: TestClient, pronto: Database[Documento], bercos: list[str]
) -> None:
    b2, b10 = bercos
    escala = incluir(operador)
    comprido = incluir(operador, navio={"nome": "Longo", "comprimento_m": 301, "capacidade": 9000})
    do_rio = pronto["bercos"].insert_one(
        {
            "porto_id": "rio",
            "identificador": "R1",
            "comprimento_max_m": 300.0,
            "tipos_carga": ["GRANEL_SOLIDO"],
            "em_manutencao": False,
        }
    )

    assert atracar(operador, escala, b10) == 422
    assert atracar(operador, comprido, b2) == 422
    assert atracar(operador, escala, str(do_rio.inserted_id)) == 404
    assert atracar(operador, str(ObjectId()), b2) == 404
    pronto["bercos"].update_one({"_id": ObjectId(b2)}, {"$set": {"em_manutencao": True}})
    assert atracar(operador, escala, b2) == 409


def test_fila_informa_os_bercos_de_cada_navio(operador: TestClient, bercos: list[str]) -> None:
    b2, _ = bercos
    longo = {"nome": "Longo", "comprimento_m": 301, "capacidade": 9000}
    primeiro = incluir(operador, "Primeiro")
    incluir(operador, "Segundo")
    incluir(operador, navio=longo)

    def situacao(rota: str) -> dict[str, tuple[bool, list[str]]]:
        resposta = operador.get(f"{SANTOS}/{rota}").json()
        fila = resposta["fila"] if rota == "painel" else resposta
        return {e["navio"]["nome"]: (e["cabe_no_porto"], e["bercos_livres"]) for e in fila}

    assert situacao("fila")["Primeiro"] == (True, [b2])
    atracar(operador, primeiro, b2)
    for rota in ("fila", "painel"):
        assert situacao(rota) == {"Segundo": (True, []), "Longo": (False, [])}


def test_previa_da_fila_por_politica(operador: TestClient) -> None:
    incluir(operador, "Conteineiro", "CONTEINERES", calado_m=14)
    incluir(operador, "Petroleiro", "GRANEL_LIQUIDO", calado_m=10)

    def nomes(politica: str) -> list[str]:
        fila = operador.get(f"{SANTOS}/fila", params={"politica": politica}).json()
        assert {escala["risco"] for escala in fila} == {"NAO_AVALIADO"}
        return [escala["navio"]["nome"] for escala in fila]

    assert nomes("ORDEM_DE_CHEGADA") == ["Conteineiro", "Petroleiro"]
    assert nomes("PRIORIDADE_DE_CARGA") == ["Petroleiro", "Conteineiro"]
    assert nomes("MARE") == ["Conteineiro", "Petroleiro"]


def test_alterar_e_cancelar_na_fila(operador: TestClient, bercos: list[str]) -> None:
    escala = incluir(operador)
    url = f"{SANTOS}/escalas/{escala}"

    assert operador.patch(url, json={"calado_m": 9.5}).json()["calado_m"] == 9.5
    assert operador.patch(url, json={}).status_code == 200
    assert operador.patch(url, json={"situacao": "ATRACADA"}).status_code == 422
    assert operador.patch(url, json={"situacao": "CANCELADA"}).status_code == 200
    assert operador.patch(url, json={"calado_m": 8}).status_code == 409
    assert atracar(operador, escala, bercos[0]) == 409
    assert operador.patch(f"{SANTOS}/escalas/{ObjectId()}", json={"calado_m": 8}).status_code == 404
    canceladas = operador.get(f"{SANTOS}/escalas", params={"situacao": "CANCELADA"}).json()
    assert [e["id"] for e in canceladas] == [escala]


@pytest.mark.parametrize("valor", ["0", "-1", "Infinity", "NaN", "1e999", '"doze"'])
def test_medida_invalida_e_recusada(operador: TestClient, valor: str) -> None:
    corpo = (
        '{"navio": {"nome": "A", "comprimento_m": 200, "capacidade": 10},'
        ' "carga": {"tipo": "GRANEL_SOLIDO", "volume": 10},'
        ' "chegou_em": "2026-01-01T00:00:00Z", "calado_m": ' + valor + "}"
    )
    resposta = operador.post(
        f"{SANTOS}/escalas", content=corpo, headers={"content-type": "application/json"}
    )

    assert resposta.status_code == 422


def test_gerenciar_bercos(admin: TestClient, bercos: list[str]) -> None:
    url = f"{SANTOS}/bercos"
    novo = {"identificador": "B3", "comprimento_max_m": 250, "tipos_carga": ["GRANEL_SOLIDO"]}

    criado = admin.post(url, json=novo)
    assert criado.status_code == 201
    assert admin.post(url, json=novo).status_code == 409
    assert [b["identificador"] for b in admin.get(url).json()] == ["B2", "B3", "B10"]

    b3 = f"{url}/{criado.json()['id']}"
    assert admin.patch(b3, json={"identificador": "B2"}).status_code == 409
    assert admin.patch(b3, json={"tipos_carga": []}).status_code == 422
    assert admin.patch(b3, json={"comprimento_max_m": 260}).json()["comprimento_max_m"] == 260
    assert admin.delete(b3).status_code == 204
    assert admin.delete(b3).status_code == 404


def test_berco_usado_nao_e_excluido(admin: TestClient, bercos: list[str]) -> None:
    url = f"{SANTOS}/bercos/{bercos[0]}"
    escala = incluir(admin)
    atracar(admin, escala, bercos[0])

    assert admin.patch(url, json={"em_manutencao": True}).status_code == 409
    registrar(admin, escala, "DESATRACACAO")
    assert admin.delete(url).status_code == 409
    assert admin.patch(url, json={"em_manutencao": True}).json()["em_manutencao"] is True


def test_operador_nao_altera_cadastros(operador: TestClient, bercos: list[str]) -> None:
    url = f"{SANTOS}/bercos"
    assert operador.get(url).status_code == 200
    assert operador.post(url, json={}).status_code == 403
    assert operador.patch(f"{url}/{bercos[0]}", json={}).status_code == 403
    assert operador.delete(f"{url}/{bercos[0]}").status_code == 403
    assert operador.patch(f"{SANTOS}/configuracao", json={}).status_code == 403


def test_configurar_porto(admin: TestClient) -> None:
    limites = {"vento_critico_ms": 12, "chuva_critica_mm": 30, "mare_minima_m": 0.5}

    resposta = admin.patch(
        f"{SANTOS}/configuracao", json={"limites": limites, "politica_padrao": "MARE"}
    )

    assert resposta.json()["limites"] == limites
    assert admin.get(f"{SANTOS}/painel").json()["porto"]["politica_padrao"] == "MARE"
    assert admin.get("/api/v1/portos/rio/painel").json()["porto"]["limites"] != limites
