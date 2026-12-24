"""Leva os documentos gravados por versões anteriores ao formato atual.

Faz parte de `scripts.importar_json` e pode rodar de novo sem efeito.
"""

from pymongo.database import Database

from app.banco import Documento
from app.dominio.escala import TipoCarga

CARGAS_ANTIGAS = {"GRANEL": TipoCarga.GRANEL_SOLIDO, "PETROLEO": TipoCarga.GRANEL_LIQUIDO}


def atualizar_dados(banco: Database[Documento]) -> None:
    for antiga, nova in CARGAS_ANTIGAS.items():
        banco["escalas"].update_many({"carga.tipo": antiga}, {"$set": {"carga.tipo": nova}})
    # Os dois nomes podem estar no mesmo berço, e a validação recusa trocar um de cada vez
    for berco in banco["bercos"].find({"tipos_carga": {"$in": list(CARGAS_ANTIGAS)}}):
        tipos = sorted({TipoCarga(tipo) for tipo in berco["tipos_carga"]})
        banco["bercos"].update_one({"_id": berco["_id"]}, {"$set": {"tipos_carga": tipos}})
