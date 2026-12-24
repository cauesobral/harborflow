from pymongo.database import Database

from app.banco import Documento


class RepositorioDePortos:
    def __init__(self, banco: Database[Documento]) -> None:
        self._portos = banco["portos"]

    def existe(self, porto_id: str) -> bool:
        return self._portos.find_one({"_id": porto_id}, {"_id": 1}) is not None
