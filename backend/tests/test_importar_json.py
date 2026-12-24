from datetime import UTC, datetime
from pathlib import Path

import pytest
from pymongo.database import Database

from app.banco import Documento
from scripts.importar_json import importar

AGORA = datetime(2026, 1, 1, 12, tzinfo=UTC)
PASTA = Path(__file__).parents[2] / "desktop"


@pytest.fixture
def importado(banco: Database[Documento]) -> Database[Documento]:
    importar(banco, PASTA, AGORA)
    return banco


@pytest.mark.parametrize(
    ("porto_id", "escalas", "bercos"),
    [("santos", 27, 9), ("rio", 6, 6), ("paranagua", 10, 5), ("suape", 10, 5)],
)
def test_importa_navios_e_bercos_de_cada_porto(
    importado: Database[Documento], porto_id: str, escalas: int, bercos: int
) -> None:
    assert importado["portos"].count_documents({"_id": porto_id}) == 1
    assert importado["escalas"].count_documents({"porto_id": porto_id}) == escalas
    assert importado["bercos"].count_documents({"porto_id": porto_id}) == bercos


def test_converte_o_navio_em_escala(importado: Database[Documento]) -> None:
    escala = importado["escalas"].find_one({"navio.nome": "MSC Aurora"}, {"_id": 0, "chegou_em": 0})

    assert escala == {
        "porto_id": "santos",
        "navio": {"nome": "MSC Aurora", "comprimento_m": 300.0, "capacidade": 6000.0},
        "calado_m": 12.5,
        "carga": {
            "tipo": "CONTEINERES",
            "volume": 4800.0,
            "origem": "Santos",
            "destino": "Roterdã",
        },
        "situacao": "NA_FILA",
    }


def test_mantem_a_ordem_da_fila(importado: Database[Documento]) -> None:
    fila = importado["escalas"].find({"porto_id": "rio"}).sort("chegou_em")

    escalas = list(fila)

    assert escalas[0]["navio"]["nome"] == "MSC Beatrice"
    assert escalas[1]["navio"]["nome"] == "Petrobras Horizonte"
    assert all(e["chegou_em"] < AGORA for e in escalas)


def test_importar_de_novo_nao_duplica_nem_desfaz_mudancas(importado: Database[Documento]) -> None:
    importado["portos"].update_one({"_id": "santos"}, {"$set": {"politica_padrao": "MARE"}})
    importado["escalas"].delete_one({"navio.nome": "MSC Aurora"})

    importar(importado, PASTA, AGORA)

    porto = importado["portos"].find_one({"_id": "santos"})
    assert porto is not None
    assert porto["politica_padrao"] == "MARE"
    assert importado["escalas"].count_documents({"porto_id": "santos"}) == 26
    assert importado["bercos"].count_documents({}) == 25


def test_atualiza_os_dados_de_versoes_anteriores(importado: Database[Documento]) -> None:
    for colecao in ("escalas", "bercos"):
        importado.command("collMod", colecao, validator={})
    importado["escalas"].update_one(
        {"navio.nome": "MSC Aurora"}, {"$set": {"carga.tipo": "GRANEL"}}
    )
    berco = importado["bercos"].find_one_and_update(
        {}, {"$set": {"tipos_carga": ["PETROLEO", "GRANEL", "CONTEINERES"]}}
    )
    assert berco is not None

    importar(importado, PASTA, AGORA)

    escala = importado["escalas"].find_one({"navio.nome": "MSC Aurora"})
    atualizado = importado["bercos"].find_one({"_id": berco["_id"]})
    assert escala is not None and atualizado is not None
    assert escala["carga"]["tipo"] == "GRANEL_SOLIDO"
    assert atualizado["tipos_carga"] == ["CONTEINERES", "GRANEL_LIQUIDO", "GRANEL_SOLIDO"]
