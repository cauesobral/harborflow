from collections.abc import Mapping

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.collation import Collation
from pymongo.database import Database

from app.banco import Documento

# B2 vem antes de B10
ORDEM_NATURAL = Collation(locale="pt", numericOrdering=True)


class RepositorioDeBercos:
    """O índice único lança `DuplicateKeyError` se o identificador já existir no porto."""

    def __init__(self, banco: Database[Documento]) -> None:
        self._bercos = banco["bercos"]

    def listar(self, porto_id: str) -> list[Documento]:
        return (
            self._bercos.find({"porto_id": porto_id})
            .sort("identificador")
            .collation(ORDEM_NATURAL)
            .to_list()
        )

    def por_id(self, porto_id: str, berco_id: ObjectId) -> Documento | None:
        return self._bercos.find_one({"_id": berco_id, "porto_id": porto_id})

    def inserir(self, berco: Documento) -> Documento:
        self._bercos.insert_one(berco)
        return berco

    def alterar(self, porto_id: str, berco_id: ObjectId, campos: Documento) -> Documento | None:
        return self._bercos.find_one_and_update(
            {"_id": berco_id, "porto_id": porto_id},
            {"$set": campos},
            return_document=ReturnDocument.AFTER,
        )

    def marcar_sem_carga(self, porto_id: str, navios: Mapping[ObjectId, str]) -> None:
        """Guarda quem ocupa cada berço sem carga a operar, e libera os outros berços."""
        self._bercos.update_many(
            {"porto_id": porto_id, "_id": {"$nin": list(navios)}, "ocupado_por": {"$ne": None}},
            {"$set": {"ocupado_por": None}},
        )
        for berco_id, navio in navios.items():
            self._bercos.update_one({"_id": berco_id}, {"$set": {"ocupado_por": navio}})

    def excluir(self, porto_id: str, berco_id: ObjectId) -> bool:
        return self._bercos.delete_one({"_id": berco_id, "porto_id": porto_id}).deleted_count == 1
