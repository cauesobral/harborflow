from datetime import UTC, datetime
from pathlib import Path

import pytest
from bson import ObjectId
from pymongo.database import Database

from app.banco import Documento
from scripts.importar_json import importar
from tests.frota_de_exemplo import incluir_bercos, incluir_frota

AGORA = datetime(2026, 1, 1, 12, tzinfo=UTC)
PASTA = Path(__file__).parents[2] / "desktop"


@pytest.fixture
def importado(banco: Database[Documento]) -> Database[Documento]:
    importar(banco, PASTA)
    return banco


@pytest.mark.parametrize(("porto_id", "bercos"), [("santos", 60), ("paranagua", 23)])
def test_importa_os_bercos_de_cada_porto(
    importado: Database[Documento], porto_id: str, bercos: int
) -> None:
    assert importado["portos"].count_documents({"_id": porto_id}) == 1
    assert importado["bercos"].count_documents({"porto_id": porto_id}) == bercos


def test_nao_importa_os_navios_de_exemplo(importado: Database[Documento]) -> None:
    assert importado["escalas"].count_documents({}) == 0


def test_exclui_os_dados_de_exemplo_de_versoes_anteriores(importado: Database[Documento]) -> None:
    incluir_frota(importado, PASTA, AGORA)
    incluir_bercos(importado, PASTA)

    assert importar(importado, PASTA) == (37, 14)

    assert importado["escalas"].count_documents({}) == 0
    assert importado["bercos"].count_documents({"nome_no_porto": {"$exists": False}}) == 0


def test_mantem_o_berco_de_exemplo_que_ja_recebeu_um_navio(importado: Database[Documento]) -> None:
    incluir_bercos(importado, PASTA)
    importado.command("collMod", "escalas", validator={})
    usado = importado["bercos"].find_one({"identificador": "B1"})
    assert usado is not None
    importado["escalas"].insert_one({"porto_id": "santos", "atracacao": {"berco_id": usado["_id"]}})

    assert importar(importado, PASTA) == (0, 13)


@pytest.mark.parametrize(
    "campos",
    [
        {"navio.nome": "Navio Cadastrado"},
        {"porto_id": "paranagua"},  # em outro porto, o nome é só coincidência
        {"navio.imo": "9811000"},
        {"registros": [{"evento": "CHEGADA", "ocorrido_em": AGORA, "registrado_em": AGORA}]},
        {"importacao": {"chaves": ["1"], "recebido": {}}},
        {"situacao": "ESPERADA"},
    ],
    ids=["outro nome", "outro porto", "com IMO", "com registros", "anunciado", "esperado"],
)
def test_mantem_os_navios_que_nao_sao_de_exemplo(
    importado: Database[Documento], campos: Documento
) -> None:
    importado.command("collMod", "escalas", validator={})
    incluir_frota(importado, PASTA, AGORA)
    importado["escalas"].update_one({"navio.nome": "Ever Given"}, {"$set": campos})

    importar(importado, PASTA)

    assert importado["escalas"].count_documents({}) == 1


def test_importar_de_novo_nao_duplica_nem_desfaz_mudancas(importado: Database[Documento]) -> None:
    importado["portos"].update_one(
        {"_id": "santos"}, {"$set": {"politica_padrao": "ORDEM_DE_CHEGADA"}}
    )

    importar(importado, PASTA)

    porto = importado["portos"].find_one({"_id": "santos"})
    assert porto is not None
    assert porto["politica_padrao"] == "ORDEM_DE_CHEGADA"
    assert importado["bercos"].count_documents({}) == 83


def test_atualiza_os_dados_de_versoes_anteriores(importado: Database[Documento]) -> None:
    incluir_frota(importado, PASTA, AGORA)
    for colecao in ("escalas", "bercos", "portos"):
        importado.command("collMod", colecao, validator={})
    atracacao = {
        "berco_id": ObjectId(),
        "berco_identificador": "B1",
        "inicio": AGORA,
        "fim": None,
        "operador_id": ObjectId(),
        "politica": "MARE",
    }
    importado["escalas"].update_one(
        {"navio.nome": "MSC Aurora"},
        {"$set": {"carga.tipo": "GRANEL", "situacao": "ATRACADA", "atracacao": atracacao}},
    )
    antigos = {"vento_critico_ms": 16.7, "chuva_critica_mm": 50.0, "mare_minima_m": 0.7}
    importado["portos"].update_one(
        {"_id": "paranagua"}, {"$set": {"limites": antigos, "politica_padrao": "ORDEM_DE_CHEGADA"}}
    )
    ajustados = {**antigos, "vento_critico_ms": 12.0}
    importado["portos"].update_one(
        {"_id": "santos"}, {"$set": {"limites": ajustados, "politica_padrao": "MARE"}}
    )
    berco = importado["bercos"].find_one_and_update(
        {}, {"$set": {"tipos_carga": ["PETROLEO", "GRANEL", "CONTEINERES"]}}
    )
    assert berco is not None

    importar(importado, PASTA)

    escala = importado["escalas"].find_one({"navio.nome": "MSC Aurora"})
    atualizado = importado["bercos"].find_one({"_id": berco["_id"]})
    assert escala is not None and atualizado is not None
    assert escala["carga"]["tipo"] == "GRANEL_SOLIDO"
    assert escala["atracacao"]["politica"] is None
    assert atualizado["tipos_carga"] == ["CONTEINERES", "GRANEL_LIQUIDO", "GRANEL_SOLIDO"]
    portos = {porto["_id"]: porto for porto in importado["portos"].find()}
    novos = {"vento_critico_ms": 10.8, "chuva_critica_mm": 0.5, "mare_minima_m": 0.7}
    assert portos["paranagua"]["limites"] == novos
    assert portos["paranagua"]["politica_padrao"] == "TIPO_DE_ATRACACAO"
    assert portos["santos"]["limites"] == ajustados
    assert portos["santos"]["politica_padrao"] == "ORDEM_DE_CHEGADA"


def test_retira_os_portos_sem_lista_oficial(importado: Database[Documento]) -> None:
    colecoes = ("portos", "bercos", "escalas", "relatorios", "previsoes", "importacoes")
    for colecao in colecoes:
        importado.command("collMod", colecao, validator={})
    for porto_id in ("rio", "suape", "santos"):
        for colecao in ("escalas", "relatorios", "previsoes"):
            importado[colecao].insert_one({"porto_id": porto_id, "hora": AGORA})
        importado["bercos"].insert_one({"porto_id": porto_id, "identificador": "NOVO"})
        importado["usuarios"].insert_one(
            {
                "nome_usuario": porto_id,
                "senha_hash": "hash",
                "senha_definida_em": AGORA,
                "perfil": "OPERADOR",
                "porto_id": porto_id,
                "ativo": True,
                "criado_em": AGORA,
            }
        )
        importado["importacoes"].insert_one({"_id": porto_id})
    importado["portos"].insert_many([{"_id": "rio"}, {"_id": "suape"}])

    importar(importado, PASTA)

    assert set(importado["portos"].distinct("_id")) == {"santos", "paranagua"}
    assert importado["importacoes"].distinct("_id") == ["santos"]
    assert set(importado["bercos"].distinct("porto_id")) == {"santos", "paranagua"}
    for colecao in ("escalas", "relatorios", "previsoes"):
        assert importado[colecao].distinct("porto_id") == ["santos"]
    contas = {conta["nome_usuario"]: conta for conta in importado["usuarios"].find()}
    assert (contas["rio"]["perfil"], contas["rio"]["porto_id"]) == ("CONSULTA", None)
    assert (contas["suape"]["perfil"], contas["suape"]["porto_id"]) == ("CONSULTA", None)
    assert (contas["santos"]["perfil"], contas["santos"]["porto_id"]) == ("OPERADOR", "santos")
