from datetime import datetime

from bson import ObjectId
from pymongo.database import Database

from app.banco import Documento


class RepositorioDeRecuperacoes:
    """Pedidos de troca de senha. O banco os apaga depois de uma hora."""

    def __init__(self, banco: Database[Documento]) -> None:
        self._recuperacoes = banco["recuperacoes"]

    def inserir(self, recuperacao: Documento) -> ObjectId:
        return self._recuperacoes.insert_one(recuperacao).inserted_id

    def contar(self, usuario_id: ObjectId, desde: datetime) -> int:
        return self._recuperacoes.count_documents(
            {"usuario_id": usuario_id, "criada_em": {"$gte": desde}}
        )

    def por_codigo(self, token_hash: str, desde: datetime) -> Documento | None:
        return self._recuperacoes.find_one({"token_hash": token_hash, "criada_em": {"$gte": desde}})

    def consumir(self, token_hash: str, desde: datetime) -> Documento | None:
        """Lê e apaga em uma só operação, para que o link valha uma única vez."""
        return self._recuperacoes.find_one_and_delete(
            {"token_hash": token_hash, "criada_em": {"$gte": desde}}
        )

    def descartar(self, recuperacao_id: ObjectId) -> None:
        self._recuperacoes.delete_one({"_id": recuperacao_id})

    def descartar_do_usuario(self, usuario_id: ObjectId) -> None:
        self._recuperacoes.delete_many({"usuario_id": usuario_id})
