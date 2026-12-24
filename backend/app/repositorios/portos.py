from pymongo import ReturnDocument
from pymongo.database import Database

from app.banco import Documento


class RepositorioDePortos:
    def __init__(self, banco: Database[Documento]) -> None:
        self._portos = banco["portos"]

    def listar(self) -> list[Documento]:
        return self._portos.find().sort("nome").to_list()

    def por_id(self, porto_id: str) -> Documento | None:
        return self._portos.find_one({"_id": porto_id})

    def alterar(self, porto_id: str, campos: Documento) -> Documento | None:
        return self._portos.find_one_and_update(
            {"_id": porto_id}, {"$set": campos}, return_document=ReturnDocument.AFTER
        )

    def existe(self, porto_id: str) -> bool:
        return self._portos.find_one({"_id": porto_id}, {"_id": 1}) is not None
