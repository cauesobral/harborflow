from datetime import datetime, timedelta

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.banco import Documento


class RepositorioDeImportacoes:
    """Um documento por porto, com a última importação e a hora em que a próxima pode ser feita."""

    def __init__(self, banco: Database[Documento]) -> None:
        self._importacoes = banco["importacoes"]

    def por_porto(self, porto_id: str) -> Documento | None:
        return self._importacoes.find_one({"_id": porto_id})

    def reservar(self, porto_id: str, agora: datetime, espera: timedelta) -> bool:
        """Só um dos pedidos simultâneos consegue. Se ele falhar, outro tenta depois da espera."""
        try:
            self._importacoes.update_one(
                {"_id": porto_id, "proxima_em": {"$lte": agora}},
                {"$set": {"proxima_em": agora + espera}},
                upsert=True,
            )
        except DuplicateKeyError:  # o documento existe, mas ainda não é hora
            return False
        return True

    def concluir(self, porto_id: str, agora: datetime, validade: timedelta) -> None:
        self._importacoes.update_one(
            {"_id": porto_id},
            {
                "$set": {"atualizada_em": agora, "proxima_em": agora + validade},
                "$unset": {"falhou_em": ""},
            },
        )

    def falhar(self, porto_id: str, agora: datetime) -> None:
        self._importacoes.update_one({"_id": porto_id}, {"$set": {"falhou_em": agora}})
