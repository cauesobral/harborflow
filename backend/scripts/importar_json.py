"""Prepara o banco e importa os portos e os berços do app desktop.

    uv run python -m scripts.importar_json

Pode rodar de novo sem duplicar dados nem desfazer mudanças feitas pela API. Os navios do app
desktop são inventados: não são importados, e os que versões anteriores importaram são excluídos.
"""

import argparse
import json
from pathlib import Path

from pymongo import UpdateOne
from pymongo.database import Database

from app.banco import Documento, criar_cliente
from app.colecoes import preparar_banco
from app.config import Config
from app.dominio.escala import SituacaoDaEscala, TipoCarga
from scripts.atualizar_dados import atualizar_dados
from scripts.portos_iniciais import PORTOS_INICIAIS

ARQUIVOS = {
    "santos": "info.json",
    "rio": "info_rio.json",
    "paranagua": "info_paranagua.json",
    "suape": "info_suape.json",
}
TIPOS_CARGA = {
    "Contêineres": TipoCarga.CONTEINERES,
    "Granel": TipoCarga.GRANEL_SOLIDO,
    "Petróleo": TipoCarga.GRANEL_LIQUIDO,
}


def _inserir_se_faltar(filtro: Documento, documento: Documento) -> UpdateOne:
    return UpdateOne(filtro, {"$setOnInsert": documento}, upsert=True)


def _excluir_exemplos(banco: Database[Documento], porto_id: str, navios: list[Documento]) -> int:
    """Só exclui quem continua na fila como foi importado, sem nenhum evento registrado."""
    return (
        banco["escalas"]
        .delete_many(
            {
                "porto_id": porto_id,
                "navio.nome": {"$in": [navio["nome"] for navio in navios]},
                "navio.imo": None,
                "situacao": SituacaoDaEscala.NA_FILA,
                "registros": {"$exists": False},
                "importacao": {"$exists": False},
            }
        )
        .deleted_count
    )


def importar(banco: Database[Documento], pasta: Path) -> int:
    """Devolve quantos navios de exemplo foram excluídos."""
    preparar_banco(banco)
    atualizar_dados(banco)
    banco["portos"].bulk_write(
        [_inserir_se_faltar({"_id": porto["_id"]}, porto) for porto in PORTOS_INICIAIS]
    )
    excluidos = 0
    for porto_id, arquivo in ARQUIVOS.items():
        dados = json.loads((pasta / arquivo).read_text(encoding="utf-8"))
        banco["bercos"].bulk_write(
            [
                _inserir_se_faltar(
                    {"porto_id": porto_id, "identificador": berco["identificador"]},
                    {
                        "comprimento_max_m": berco["capacidade"],
                        "tipos_carga": [TIPOS_CARGA[t] for t in berco["tipos_carga_aceita"]],
                        "em_manutencao": False,
                    },
                )
                for berco in dados["bercos"]
            ]
        )
        excluidos += _excluir_exemplos(banco, porto_id, dados["navios"])
    return excluidos


def main() -> None:
    parser = argparse.ArgumentParser(description="Importa os dados do app desktop.")
    parser.add_argument(
        "--pasta",
        type=Path,
        default=Path(__file__).parents[2] / "desktop",
        help="pasta com os arquivos info*.json",
    )
    pasta = parser.parse_args().pasta

    config = Config()
    with criar_cliente(config) as cliente:
        banco = cliente[config.mongodb_banco]
        print(f"navios de exemplo excluídos: {importar(banco, pasta)}")
        for nome in ("portos", "bercos", "escalas"):
            print(f"{nome}: {banco[nome].count_documents({})}")


if __name__ == "__main__":
    main()
