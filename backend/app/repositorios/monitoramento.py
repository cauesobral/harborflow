from collections import Counter
from datetime import datetime

from pymongo.database import Database

from app.banco import Documento
from app.dominio.escala import SituacaoDaEscala

ATIVAS = (SituacaoDaEscala.ESPERADA, SituacaoDaEscala.NA_FILA, SituacaoDaEscala.ATRACADA)


class RepositorioDeMonitoramento:
    """Contagens do sistema inteiro, sem dados de pessoas nem de navios."""

    def __init__(self, banco: Database[Documento]) -> None:
        self._banco = banco

    def conferir(self) -> None:
        """Lança `PyMongoError` se o banco não responder."""
        self._banco.command("ping")

    def importacoes(self) -> list[Documento]:
        return self._banco["importacoes"].find().to_list()

    def escalas_ativas(self) -> Counter[tuple[str, str]]:
        """Por porto e situação."""
        return self._contar("escalas", {"situacao": {"$in": list(ATIVAS)}}, "porto_id", "situacao")

    def bercos(self) -> Counter[tuple[str, bool]]:
        """Por porto e se está em manutenção."""
        return self._contar("bercos", {}, "porto_id", "em_manutencao")

    def relatorios(self) -> Counter[tuple[str]]:
        """Por situação, nos 7 dias em que o banco guarda os pedidos."""
        return self._contar("relatorios", {}, "situacao")

    def acessos(self, desde: datetime) -> Counter[tuple[str]]:
        """Por evento. As visitas à demonstração não são registradas."""
        return self._contar("acessos", {"ocorrido_em": {"$gte": desde}}, "evento")

    def _contar(self, colecao: str, filtro: Documento, *campos: str) -> Counter:
        """Equivale a um `SELECT campos, COUNT(*) ... GROUP BY campos`."""
        grupos = self._banco[colecao].aggregate(
            [
                {"$match": filtro},
                {"$group": {"_id": [f"${campo}" for campo in campos], "total": {"$sum": 1}}},
            ]
        )
        return Counter({tuple(grupo["_id"]): grupo["total"] for grupo in grupos})
