"""Prepara o banco e cadastra os portos e os berços reais.

    uv run python -m scripts.importar_json

Pode rodar de novo sem duplicar dados nem desfazer mudanças feitas pela API. Os navios e os berços
do app desktop são inventados: não são importados, e os que versões anteriores importaram são
excluídos, se ninguém os usou.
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
from app.repositorios.escalas import RepositorioDeEscalas
from scripts.atualizar_dados import atualizar_dados
from scripts.bercos_oficiais import BERCOS_OFICIAIS
from scripts.portos_iniciais import PORTOS_INICIAIS

ARQUIVOS = {
    "santos": "info.json",
    "paranagua": "info_paranagua.json",
}
TIPOS_CARGA = {
    "Contêineres": TipoCarga.CONTEINERES,
    "Granel": TipoCarga.GRANEL_SOLIDO,
    "Petróleo": TipoCarga.GRANEL_LIQUIDO,
}


def _inserir_se_faltar(filtro: Documento, documento: Documento) -> UpdateOne:
    return UpdateOne(filtro, {"$setOnInsert": documento}, upsert=True)


def _excluir_bercos(banco: Database[Documento], porto_id: str, bercos: list[Documento]) -> int:
    """Os de exemplo. O que já recebeu um navio fica, porque o histórico aponta para ele."""
    escalas = RepositorioDeEscalas(banco)
    nomes = [berco["identificador"] for berco in bercos]
    excluir = [
        berco["_id"]
        for berco in banco["bercos"].find({"porto_id": porto_id, "identificador": {"$in": nomes}})
        if not escalas.usa_berco(porto_id, berco["_id"])
    ]
    return banco["bercos"].delete_many({"_id": {"$in": excluir}}).deleted_count


def _excluir_navios(banco: Database[Documento], porto_id: str, navios: list[Documento]) -> int:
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


def importar(banco: Database[Documento], pasta: Path) -> tuple[int, int]:
    """Devolve quantos navios e quantos berços de exemplo foram excluídos."""
    preparar_banco(banco)
    atualizar_dados(banco)
    banco["portos"].bulk_write(
        [_inserir_se_faltar({"_id": porto["_id"]}, porto) for porto in PORTOS_INICIAIS]
    )
    navios = bercos = 0
    for porto_id, arquivo in ARQUIVOS.items():
        dados = json.loads((pasta / arquivo).read_text(encoding="utf-8"))
        banco["bercos"].bulk_write(
            [
                _inserir_se_faltar(
                    {"porto_id": porto_id, "nome_no_porto": berco["nome_no_porto"]},
                    {campo: valor for campo, valor in berco.items() if campo != "nome_no_porto"},
                )
                for berco in BERCOS_OFICIAIS[porto_id]
            ]
        )
        navios += _excluir_navios(banco, porto_id, dados["navios"])
        bercos += _excluir_bercos(banco, porto_id, dados["bercos"])
    return navios, bercos


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepara o banco do HarborFlow.")
    parser.add_argument(
        "--pasta",
        type=Path,
        default=Path(__file__).parents[2] / "desktop",
        help="pasta com os info*.json, que dizem quais dados são de exemplo",
    )
    pasta = parser.parse_args().pasta

    config = Config()
    with criar_cliente(config) as cliente:
        banco = cliente[config.mongodb_banco]
        navios, bercos = importar(banco, pasta)
        print(f"navios de exemplo excluídos: {navios}")
        print(f"berços de exemplo excluídos: {bercos}")
        for nome in ("portos", "bercos", "escalas"):
            print(f"{nome}: {banco[nome].count_documents({})}")


if __name__ == "__main__":
    main()
