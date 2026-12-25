from datetime import datetime

from bson import ObjectId
from pymongo import DESCENDING
from pymongo.database import Database

from app.banco import Documento
from app.dominio.usuario import EventoDeAcesso


class RepositorioDeAcessos:
    def __init__(self, banco: Database[Documento]) -> None:
        self._acessos = banco["acessos"]

    def registrar(self, acesso: Documento) -> ObjectId:
        return self._acessos.insert_one(acesso).inserted_id

    def confirmar_login(self, acesso_id: ObjectId) -> None:
        self._acessos.update_one({"_id": acesso_id}, {"$set": {"evento": EventoDeAcesso.LOGIN}})

    def descartar(self, acesso_id: ObjectId) -> None:
        self._acessos.delete_one({"_id": acesso_id})

    def contar_falhas(self, conta: str, ip: str | None, desde: datetime) -> int:
        """Conta as falhas da conta neste IP desde `desde` ou desde o último login, se posterior."""
        origem = {"conta": conta, "ip": ip}
        ultimo_login = self._acessos.find_one(
            {**origem, "evento": EventoDeAcesso.LOGIN, "ocorrido_em": {"$gte": desde}},
            sort=[("ocorrido_em", DESCENDING)],
        )
        periodo = {"$gt": ultimo_login["ocorrido_em"]} if ultimo_login else {"$gte": desde}
        return self._acessos.count_documents(
            {**origem, "evento": EventoDeAcesso.FALHA, "ocorrido_em": periodo}
        )

    def contar_falhas_do_ip(self, ip: str | None, desde: datetime) -> int:
        """Conta as falhas deste IP em qualquer conta."""
        if ip is None:
            return 0
        return self._acessos.count_documents(
            {"ip": ip, "evento": EventoDeAcesso.FALHA, "ocorrido_em": {"$gte": desde}}
        )

    def listar(self, usuario_id: ObjectId | None, pular: int, limite: int) -> list[Documento]:
        filtro = {} if usuario_id is None else {"usuario_id": usuario_id}
        return self._acessos.aggregate(
            [
                {"$match": filtro},
                {"$sort": {"ocorrido_em": DESCENDING, "_id": DESCENDING}},
                {"$skip": pular},
                {"$limit": limite},
                # Equivale a um LEFT JOIN com usuarios
                {
                    "$lookup": {
                        "from": "usuarios",
                        "localField": "usuario_id",
                        "foreignField": "_id",
                        "pipeline": [{"$project": {"nome_usuario": 1}}],
                        "as": "usuario",
                    }
                },
                {"$set": {"nome_usuario": {"$first": "$usuario.nome_usuario"}}},
                {"$unset": ["usuario", "conta"]},
            ]
        ).to_list()
