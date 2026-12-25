from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.database import Database

from app.banco import Documento
from app.dominio.usuario import Perfil


class RepositorioDeUsuarios:
    def __init__(self, banco: Database[Documento]) -> None:
        self._usuarios = banco["usuarios"]

    def por_id(self, usuario_id: ObjectId) -> Documento | None:
        return self._usuarios.find_one({"_id": usuario_id})

    def por_nome(self, nome_usuario: str) -> Documento | None:
        return self._usuarios.find_one({"nome_usuario": nome_usuario})

    def por_email(self, email: str) -> Documento | None:
        return self._usuarios.find_one({"email": email})

    def por_google_id(self, google_id: str) -> Documento | None:
        return self._usuarios.find_one({"google_id": google_id})

    def visitante_ativo(self) -> Documento | None:
        return self._usuarios.find_one({"perfil": Perfil.VISITANTE, "ativo": True})

    def ha_outro_administrador(self, usuario_id: ObjectId) -> bool:
        outro = {"perfil": Perfil.ADMINISTRADOR, "ativo": True, "_id": {"$ne": usuario_id}}
        return self._usuarios.find_one(outro, {"_id": 1}) is not None

    def listar(self) -> list[Documento]:
        return self._usuarios.find({}, {"senha_hash": 0}).sort("nome_usuario").to_list()

    def inserir(self, usuario: Documento) -> Documento:
        """Grava o usuário. Os índices únicos lançam `DuplicateKeyError` se o nome,
        o e-mail ou a conta do Google já existir."""
        self._usuarios.insert_one(usuario)
        return usuario

    def alterar(self, usuario_id: ObjectId, campos: Documento) -> Documento | None:
        return self._usuarios.find_one_and_update(
            {"_id": usuario_id}, {"$set": campos}, return_document=ReturnDocument.AFTER
        )

    def excluir(self, usuario_id: ObjectId) -> None:
        self._usuarios.delete_one({"_id": usuario_id})
