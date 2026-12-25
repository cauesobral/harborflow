from datetime import UTC, datetime
from pathlib import Path

import pytest
from bson import ObjectId
from pymongo.database import Database

from app.banco import Documento
from scripts.importar_json import importar
from tests.frota_de_exemplo import incluir_frota

AGORA = datetime(2026, 1, 1, 12, tzinfo=UTC)
PASTA = Path(__file__).parents[2] / "desktop"


@pytest.fixture
def importado(banco: Database[Documento]) -> Database[Documento]:
    importar(banco, PASTA)
    return banco


@pytest.mark.parametrize(
    ("porto_id", "bercos"), [("santos", 9), ("rio", 6), ("paranagua", 5), ("suape", 5)]
)
def test_importa_os_bercos_de_cada_porto(
    importado: Database[Documento], porto_id: str, bercos: int
) -> None:
    assert importado["portos"].count_documents({"_id": porto_id}) == 1
    assert importado["bercos"].count_documents({"porto_id": porto_id}) == bercos


def test_nao_importa_os_navios_de_exemplo(importado: Database[Documento]) -> None:
    assert importado["escalas"].count_documents({}) == 0


def test_exclui_os_navios_de_exemplo_de_versoes_anteriores(importado: Database[Documento]) -> None:
    incluir_frota(importado, PASTA, AGORA)

    assert importar(importado, PASTA) == 53

    assert importado["escalas"].count_documents({}) == 0


@pytest.mark.parametrize(
    "campos",
    [
        {"navio.nome": "Navio Cadastrado"},
        {"porto_id": "rio"},  # em outro porto, o nome é só coincidência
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
    assert importado["bercos"].count_documents({}) == 25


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
        {"_id": "rio"}, {"$set": {"limites": antigos, "politica_padrao": "ORDEM_DE_CHEGADA"}}
    )
    ajustados = {**antigos, "vento_critico_ms": 12.0}
    importado["portos"].update_one(
        {"_id": "suape"}, {"$set": {"limites": ajustados, "politica_padrao": "MARE"}}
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
    novos = {"vento_critico_ms": 7.7, "chuva_critica_mm": 0.5, "mare_minima_m": 0.7}
    assert portos["rio"]["limites"] == novos
    assert portos["rio"]["politica_padrao"] == "TIPO_DE_ATRACACAO"
    assert portos["suape"]["limites"] == ajustados
    assert portos["suape"]["politica_padrao"] == "ORDEM_DE_CHEGADA"
