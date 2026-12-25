"""Leva os documentos gravados por versões anteriores ao formato atual.

Faz parte de `scripts.importar_json` e pode rodar de novo sem efeito.
"""

from datetime import UTC, datetime

from pymongo.database import Database

from app.banco import Documento
from app.dominio.escala import TipoCarga
from app.dominio.politicas import NomeDaPolitica
from app.dominio.usuario import Perfil
from scripts.portos_iniciais import PORTOS_INICIAIS

CARGAS_ANTIGAS = {"GRANEL": TipoCarga.GRANEL_SOLIDO, "PETROLEO": TipoCarga.GRANEL_LIQUIDO}
POLITICAS_ANTIGAS = ["PRIORIDADE_DE_CARGA", "MARE"]
# Não publicam uma lista completa de navios esperados
PORTOS_RETIRADOS = ["rio", "suape"]
# Padrões do app desktop, iguais para todos os portos
LIMITES_ANTIGOS = {"limites.vento_critico_ms": 16.7, "limites.chuva_critica_mm": 50.0}


def atualizar_dados(banco: Database[Documento]) -> None:
    _retirar_portos(banco)
    _atualizar_portos(banco)
    _antecipar_importacao(banco)
    # O histórico passou a ser ordenado pela chegada, com outro índice
    if "historico_do_porto" in banco["escalas"].index_information():
        banco["escalas"].drop_index("historico_do_porto")
    # A validação confere o documento inteiro: tudo o que mudou nele vai em uma escrita só
    antigas = {
        "$or": [
            {"carga.tipo": {"$in": list(CARGAS_ANTIGAS)}},
            {"atracacao.politica": {"$in": POLITICAS_ANTIGAS}},
        ]
    }
    for escala in banco["escalas"].find(antigas):
        campos: Documento = {"carga.tipo": TipoCarga(escala["carga"]["tipo"])}
        if (escala.get("atracacao") or {}).get("politica") in POLITICAS_ANTIGAS:
            campos["atracacao.politica"] = None
        banco["escalas"].update_one({"_id": escala["_id"]}, {"$set": campos})
    # Os dois nomes podem estar no mesmo berço, e a validação recusa trocar um de cada vez
    for berco in banco["bercos"].find({"tipos_carga": {"$in": list(CARGAS_ANTIGAS)}}):
        tipos = sorted({TipoCarga(tipo) for tipo in berco["tipos_carga"]})
        banco["bercos"].update_one({"_id": berco["_id"]}, {"$set": {"tipos_carga": tipos}})


def _antecipar_importacao(banco: Database[Documento]) -> None:
    """Faz a próxima abertura do site ler as listas, sem esperar a hora que faltava."""
    banco["importacoes"].update_many({}, {"$set": {"proxima_em": datetime(2026, 1, 1, tzinfo=UTC)}})


def _retirar_portos(banco: Database[Documento]) -> None:
    """Exclui os portos e tudo o que é deles. As contas ficam, só para consulta."""
    do_porto = {"porto_id": {"$in": PORTOS_RETIRADOS}}
    banco["usuarios"].update_many(do_porto, {"$set": {"perfil": Perfil.CONSULTA, "porto_id": None}})
    for colecao in ("escalas", "bercos", "previsoes", "relatorios"):
        banco[colecao].delete_many(do_porto)
    for colecao in ("importacoes", "portos"):
        banco[colecao].delete_many({"_id": {"$in": PORTOS_RETIRADOS}})


def _atualizar_portos(banco: Database[Documento]) -> None:
    for porto in PORTOS_INICIAIS:
        # Quem já ajustou os limites fica com os seus
        banco["portos"].update_one(
            {"_id": porto["_id"], **LIMITES_ANTIGOS},
            {
                "$set": {
                    "limites.vento_critico_ms": porto["limites"]["vento_critico_ms"],
                    "limites.chuva_critica_mm": porto["limites"]["chuva_critica_mm"],
                    "politica_padrao": porto["politica_padrao"],
                }
            },
        )
    for porto in banco["portos"].find({"politica_padrao": {"$in": POLITICAS_ANTIGAS}}):
        nova = NomeDaPolitica(porto["politica_padrao"])
        banco["portos"].update_one({"_id": porto["_id"]}, {"$set": {"politica_padrao": nova}})
