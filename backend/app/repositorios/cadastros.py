from datetime import datetime

from bson import ObjectId
from pymongo.database import Database

from app.banco import Documento


class RepositorioDeCadastros:
    """Cadastros à espera da confirmação do e-mail. O banco os apaga depois de um dia."""

    def __init__(self, banco: Database[Documento]) -> None:
        self._cadastros = banco["cadastros"]

    def inserir(self, cadastro: Documento) -> ObjectId:
        return self._cadastros.insert_one(cadastro).inserted_id

    def contar(self, email: str, desde: datetime) -> int:
        return self._cadastros.count_documents({"email": email, "criada_em": {"$gte": desde}})

    def por_codigo(self, token_hash: str, desde: datetime) -> Documento | None:
        return self._cadastros.find_one({"token_hash": token_hash, "criada_em": {"$gte": desde}})

    def descartar(self, cadastro_id: ObjectId) -> None:
        self._cadastros.delete_one({"_id": cadastro_id})

    def descartar_do_email(self, email: str) -> None:
        self._cadastros.delete_many({"email": email})
