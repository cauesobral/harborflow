from datetime import datetime

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.database import Database

from app.banco import Documento
from app.dominio.escala import SituacaoDaEscala

CAMPOS_CONFERIDOS = (
    "_id",
    "porto_id",
    "situacao",
    "navio",
    "carga",
    "calado_m",
    "tipo_de_atracacao",
    "anuencias",
    "chegada_prevista",
    "chegou_em",
    "na_fila_desde",
    "atracacao",
    "atracacoes_anteriores",
)


class RepositorioDeEscalas:
    """Cada mudança confere, no próprio filtro da escrita, se a escala ainda é a que foi lida.

    Assim, dois pedidos simultâneos nunca aplicam a mesma mudança: o segundo não encontra o
    documento e recebe None.
    """

    def __init__(self, banco: Database[Documento]) -> None:
        self._escalas = banco["escalas"]

    def por_id(self, porto_id: str, escala_id: ObjectId) -> Documento | None:
        return self._escalas.find_one({"_id": escala_id, "porto_id": porto_id})

    def listar(
        self, porto_id: str, situacao: SituacaoDaEscala, pular: int = 0, limite: int = 0
    ) -> list[Documento]:
        """Da chegada mais antiga para a mais nova. `limite` zero traz todas."""
        chegada = "chegada_prevista" if situacao == SituacaoDaEscala.ESPERADA else "chegou_em"
        return (
            self._escalas.find({"porto_id": porto_id, "situacao": situacao})
            .sort([(chegada, ASCENDING), ("_id", ASCENDING)])
            .skip(pular)
            .limit(limite)
            .to_list()
        )

    def atracadas_por_berco(self, porto_id: str) -> dict[ObjectId, Documento]:
        atracadas = self.listar(porto_id, SituacaoDaEscala.ATRACADA)
        return {escala["atracacao"]["berco_id"]: escala for escala in atracadas}

    def historico(self, porto_id: str, pular: int, limite: int) -> list[Documento]:
        return (
            self._escalas.find({"porto_id": porto_id, "situacao": SituacaoDaEscala.CONCLUIDA})
            .sort([("atracacao.inicio", DESCENDING), ("_id", DESCENDING)])
            .skip(pular)
            .limit(limite)
            .to_list()
        )

    def usa_berco(self, porto_id: str, berco_id: ObjectId, *, so_atracadas: bool = False) -> bool:
        filtro: Documento = {"porto_id": porto_id}
        if so_atracadas:
            filtro |= {"situacao": SituacaoDaEscala.ATRACADA, "atracacao.berco_id": berco_id}
        else:
            filtro["$or"] = [
                {"atracacao.berco_id": berco_id},
                {"atracacoes_anteriores.berco_id": berco_id},
            ]
        return self._escalas.find_one(filtro, {"_id": 1}) is not None

    def ha_outro_navio(
        self, berco_id: ObjectId, inicio: datetime, fim: datetime | None, exceto: ObjectId
    ) -> bool:
        """Se outra escala ocupou o berço em parte do período. `fim` None vai até agora."""
        # `$not` com `$lte` também aceita `fim` nulo, de quem ainda está no berço
        periodo: Documento = {"berco_id": berco_id, "fim": {"$not": {"$lte": inicio}}}
        if fim:
            periodo["inicio"] = {"$lt": fim}
        atual = {f"atracacao.{campo}": condicao for campo, condicao in periodo.items()}
        filtro: Documento = {
            "_id": {"$ne": exceto},
            "$or": [atual, {"atracacoes_anteriores": {"$elemMatch": periodo}}],
        }
        return self._escalas.find_one(filtro, {"_id": 1}) is not None

    def inserir(self, escala: Documento) -> Documento:
        self._escalas.insert_one(escala)
        return escala

    def alterar(
        self, lida: Documento, campos: Documento, registro: Documento | None = None
    ) -> Documento | None:
        """Altera a escala se ela não mudou desde a leitura, e guarda o registro do evento.

        O índice único parcial lança `DuplicateKeyError` se o berço já estiver ocupado.
        """
        mudanca: Documento = {"$set": campos}
        if registro:
            mudanca["$push"] = {"registros": registro}
        return self._escalas.find_one_and_update(
            {campo: lida.get(campo) for campo in CAMPOS_CONFERIDOS},
            mudanca,
            return_document=ReturnDocument.AFTER,
        )
