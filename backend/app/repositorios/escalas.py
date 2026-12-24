from datetime import datetime

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.database import Database

from app.banco import Documento
from app.dominio.escala import SituacaoDaEscala


class RepositorioDeEscalas:
    """Cada mudança de situação confere a situação atual no próprio filtro da escrita.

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
        return (
            self._escalas.find({"porto_id": porto_id, "situacao": situacao})
            .sort([("chegou_em", ASCENDING), ("_id", ASCENDING)])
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
        filtro: Documento = {"porto_id": porto_id, "atracacao.berco_id": berco_id}
        if so_atracadas:
            filtro["situacao"] = SituacaoDaEscala.ATRACADA
        return self._escalas.find_one(filtro, {"_id": 1}) is not None

    def inserir(self, escala: Documento) -> Documento:
        self._escalas.insert_one(escala)
        return escala

    def alterar_na_fila(
        self, porto_id: str, escala_id: ObjectId, campos: Documento
    ) -> Documento | None:
        return self._escalas.find_one_and_update(
            {"_id": escala_id, "porto_id": porto_id, "situacao": SituacaoDaEscala.NA_FILA},
            {"$set": campos},
            return_document=ReturnDocument.AFTER,
        )

    def atracar(self, escala: Documento, atracacao: Documento) -> Documento | None:
        """Atraca a escala se ela não mudou desde a leitura.

        O índice único parcial lança `DuplicateKeyError` se o berço já estiver ocupado.
        """
        lida = {campo: escala[campo] for campo in ("_id", "porto_id", "navio", "carga", "calado_m")}
        return self._escalas.find_one_and_update(
            {**lida, "situacao": SituacaoDaEscala.NA_FILA},
            {"$set": {"situacao": SituacaoDaEscala.ATRACADA, "atracacao": atracacao}},
            return_document=ReturnDocument.AFTER,
        )

    def liberar(self, porto_id: str, escala_id: ObjectId, fim: datetime) -> Documento | None:
        return self._escalas.find_one_and_update(
            {"_id": escala_id, "porto_id": porto_id, "situacao": SituacaoDaEscala.ATRACADA},
            {"$set": {"situacao": SituacaoDaEscala.CONCLUIDA, "atracacao.fim": fim}},
            return_document=ReturnDocument.AFTER,
        )

    def liberar_todas(self, porto_id: str, fim: datetime) -> int:
        return self._escalas.update_many(
            {"porto_id": porto_id, "situacao": SituacaoDaEscala.ATRACADA},
            {"$set": {"situacao": SituacaoDaEscala.CONCLUIDA, "atracacao.fim": fim}},
        ).modified_count
