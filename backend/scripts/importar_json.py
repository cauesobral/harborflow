"""Prepara o banco e importa os portos, navios e berços do app desktop.

    uv run python -m scripts.importar_json

Pode rodar de novo sem duplicar dados nem desfazer mudanças feitas pela API.
"""

import argparse
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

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


def _para_escala(porto_id: str, navio: dict[str, Any], chegou_em: datetime) -> Documento:
    return {
        "porto_id": porto_id,
        "navio": {
            "nome": navio["nome"],
            "comprimento_m": navio["tamanho"],
            "capacidade": navio["capacidade"],
        },
        "calado_m": navio["calado"],
        "carga": {
            "tipo": TIPOS_CARGA[navio["carga_tipo"]],
            "volume": navio["carga_volume"],
            "origem": navio["carga_origem"],
            "destino": navio["carga_destino"],
        },
        "chegou_em": chegou_em,
        "situacao": SituacaoDaEscala.NA_FILA,
    }


def _inserir_se_faltar(filtro: Documento, documento: Documento) -> UpdateOne:
    return UpdateOne(filtro, {"$setOnInsert": documento}, upsert=True)


def importar(banco: Database[Documento], pasta: Path, agora: datetime) -> None:
    preparar_banco(banco)
    atualizar_dados(banco)
    banco["portos"].bulk_write(
        [_inserir_se_faltar({"_id": porto["_id"]}, porto) for porto in PORTOS_INICIAIS]
    )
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
        if banco["escalas"].find_one({"porto_id": porto_id}) is None:
            # O JSON só guarda a ordem da fila: a chegada é fictícia, um navio por hora
            navios = dados["navios"]
            banco["escalas"].insert_many(
                [
                    _para_escala(porto_id, navio, agora - timedelta(hours=len(navios) - posicao))
                    for posicao, navio in enumerate(navios)
                ]
            )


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
        importar(banco, pasta, datetime.now(UTC))
        for nome in ("portos", "bercos", "escalas"):
            print(f"{nome}: {banco[nome].count_documents({})}")


if __name__ == "__main__":
    main()
