from datetime import datetime

from bson import ObjectId
from pymongo.database import Database

from app.banco import Documento


class RepositorioDeFotos:
    """Fotos das contas. Ficam fora de `usuarios`, que é lido a cada requisição."""

    def __init__(self, banco: Database[Documento]) -> None:
        self._fotos = banco["fotos"]

    def do_usuario(self, usuario_id: ObjectId) -> bytes | None:
        foto = self._fotos.find_one({"_id": usuario_id})
        return foto["imagem"] if foto else None

    def gravar(self, usuario_id: ObjectId, imagem: bytes, agora: datetime) -> None:
        self._fotos.replace_one(
            {"_id": usuario_id}, {"imagem": imagem, "enviada_em": agora}, upsert=True
        )

    def apagar(self, usuario_id: ObjectId) -> None:
        self._fotos.delete_one({"_id": usuario_id})
