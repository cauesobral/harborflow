"""Importa para o histórico as estadias já encerradas de `scripts/historico/AAAA.csv`.

    uv run python -m scripts.importar_historico             # importa ou atualiza
    uv run python -m scripts.importar_historico --remover   # desfaz

Todas entram como navios que já saíram: não passam pela fila, pelos alertas nem pelo plano. O que
as fontes não trazem fica nulo. Pode rodar de novo sem duplicar. A origem e a montagem dos arquivos
estão em `scripts/montar_historico.py`.
"""

import argparse
import csv
from collections.abc import Iterator
from datetime import UTC, date, datetime
from itertools import groupby
from pathlib import Path
from zoneinfo import ZoneInfo

from bson import ObjectId
from pymongo import DeleteOne, InsertOne, ReplaceOne
from pymongo.database import Database

from app.banco import Documento, criar_cliente
from app.colecoes import preparar_banco
from app.config import Config
from app.dominio.anuncio import MESMA_VIAGEM
from app.dominio.escala import SituacaoDaEscala, TipoCarga
from app.repositorios.navios import RepositorioDeNavios

PASTA = Path(__file__).with_name("historico")
BRASILIA = ZoneInfo("America/Sao_Paulo")
# O Porto sem Papel só publica quem já atracou, então faltam os que chegaram perto do fim dos dados
# e ainda esperavam um berço. Dos meses inteiros, julho é o único afetado
COBERTURA = {"historico_de": date(2026, 1, 1), "historico_ate": date(2026, 6, 30)}
DO_CASCO = ("comprimento_m", "capacidade", "boca_m", "arqueacao_bruta")

Linha = dict[str, str]


def ler(pasta: Path) -> Iterator[list[Linha]]:
    """As linhas de cada estadia, uma por berço."""
    for arquivo in sorted(pasta.glob("*.csv")):
        with arquivo.open(encoding="utf-8", newline="") as texto:
            for _, linhas in groupby(
                csv.DictReader(texto), key=lambda linha: (linha["porto"], linha["duvs"])
            ):
                yield list(linhas)


def importar(banco: Database[Documento], pasta: Path = PASTA) -> tuple[int, int]:
    """Devolve quantas estadias entraram e quantas já estavam no banco por outro caminho."""
    preparar_banco(banco)
    estadias = list(ler(pasta))
    bercos = {
        (berco["porto_id"], berco.get("nome_no_porto") or berco["identificador"]): berco
        for berco in banco["bercos"].find()
    }
    cadastro = RepositorioDeNavios(banco).por_imos(
        list({linhas[0]["imo"] for linhas in estadias if linhas[0]["imo"]})
    )
    importadas: dict[tuple[str, str], ObjectId] = {}
    acompanhadas: dict[tuple[str, str], ObjectId] = {}
    chegadas: dict[tuple[str, str], list[datetime]] = {}
    for escala in banco["escalas"].find():
        importacao = escala.get("importacao", {})
        # Um operador corrigiu algo: o arquivo não desfaz
        intocada = importacao.get("historico") and not escala.get("registros")
        destino = importadas if intocada else acompanhadas
        for chave in importacao.get("chaves", []):
            destino[escala["porto_id"], chave] = escala["_id"]
        if not intocada and escala["navio"].get("imo") and escala.get("chegou_em"):
            navio = (escala["porto_id"], escala["navio"]["imo"])
            chegadas.setdefault(navio, []).append(escala["chegou_em"])

    escritas: list[InsertOne[Documento] | ReplaceOne[Documento] | DeleteOne] = []
    repetidas = 0
    for linhas in estadias:
        nova = _escala(linhas, cadastro, bercos)
        porto_id, duvs = nova["porto_id"], nova["importacao"]["chaves"]
        do_navio = chegadas.get((porto_id, nova["navio"]["imo"]), [])
        if any((porto_id, duv) in acompanhadas for duv in duvs) or any(
            abs(chegada - nova["chegou_em"]) <= MESMA_VIAGEM for chegada in do_navio
        ):
            repetidas += 1
            continue
        anteriores = {importadas[porto_id, duv] for duv in duvs if (porto_id, duv) in importadas}
        if len(anteriores) == 1:
            escritas.append(ReplaceOne({"_id": anteriores.pop()}, nova))
            continue
        # Dois documentos que o arquivo novo reconheceu como a mesma viagem
        escritas += [DeleteOne({"_id": anterior}) for anterior in anteriores]
        escritas.append(InsertOne(nova))
    if escritas:
        banco["escalas"].bulk_write(escritas)
    for porto_id in {linhas[0]["porto"] for linhas in estadias}:
        banco["importacoes"].update_one(
            {"_id": porto_id},
            {
                "$set": {campo: dia.isoformat() for campo, dia in COBERTURA.items()},
                "$setOnInsert": {"proxima_em": datetime.now(UTC)},
            },
            upsert=True,
        )
    return len(estadias) - repetidas, repetidas


def remover(banco: Database[Documento]) -> int:
    """Desfaz a importação, também do que um operador tiver corrigido."""
    banco["importacoes"].update_many({}, {"$unset": dict.fromkeys(COBERTURA, "")})
    return banco["escalas"].delete_many({"importacao.historico": True}).deleted_count


def _escala(
    linhas: list[Linha],
    cadastro: dict[str, Documento],
    bercos: dict[tuple[str, str], Documento],
) -> Documento:
    linha = linhas[0]
    porto_id, imo = linha["porto"], linha["imo"] or None
    casco = cadastro.get(imo, {}) if imo else {}
    *anteriores, atual = (
        _atracacao(passagem, bercos.get((porto_id, passagem["berco"]))) for passagem in linhas
    )
    return {
        "porto_id": porto_id,
        "navio": {
            "nome": linha["navio"],
            "imo": imo,
            **{campo: casco.get(campo) for campo in DO_CASCO},
        },
        "calado_m": None,
        "carga": {
            "tipo": TipoCarga(linha["carga"]) if linha["carga"] else None,
            "volume": float(linha["volume"]) if linha["volume"] else None,
            "origem": linha["origem"],
            "destino": linha["destino"],
        },
        # Sem a chegada, a hora da atracação situa o navio no tempo (`chegada_informada`)
        "chegou_em": _data(linha["chegou_em"] or linha["atracou_em"]),
        "situacao": SituacaoDaEscala.CONCLUIDA,
        "atracacao": atual,
        **({"atracacoes_anteriores": anteriores} if anteriores else {}),
        "importacao": {"chaves": linha["duvs"].split(), "recebido": {}, "historico": True},
    }


def _atracacao(passagem: Linha, berco: Documento | None) -> Documento:
    return {
        "berco_id": berco and berco["_id"],
        "berco_identificador": berco["identificador"] if berco else passagem["berco"] or None,
        "inicio": _data(passagem["atracou_em"]),
        "operacao_inicio": _data(passagem["operacao_inicio"]),
        "operacao_fim": _data(passagem["operacao_fim"]),
        "fim": _data(passagem["saiu_em"]),
        "operador_id": None,
        "politica": None,
        "paradas": [],
    }


def _data(texto: str) -> datetime | None:
    """O arquivo traz a hora de Brasília."""
    if not texto:
        return None
    return datetime.fromisoformat(texto).replace(tzinfo=BRASILIA).astimezone(UTC)


def main() -> None:
    parser = argparse.ArgumentParser(description="Importa o histórico dos dados abertos.")
    parser.add_argument("--remover", action="store_true", help="exclui o que foi importado")
    desfazer = parser.parse_args().remover
    config = Config()
    with criar_cliente(config) as cliente:
        banco = cliente[config.mongodb_banco]
        if desfazer:
            print(f"escalas do histórico excluídas: {remover(banco)}")
            return
        importadas, repetidas = importar(banco)
        print(f"escalas do histórico: {importadas}")
        print(f"já acompanhadas pelo sistema, mantidas como estavam: {repetidas}")


if __name__ == "__main__":
    main()
