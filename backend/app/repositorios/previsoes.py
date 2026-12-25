from datetime import datetime

from pymongo import UpdateOne
from pymongo.database import Database

from app.banco import Documento
from app.dominio.risco import Fonte


class RepositorioDePrevisoes:
    """Um documento por porto e hora, com o clima e a maré. As horas passadas são mantidas."""

    def __init__(self, banco: Database[Documento]) -> None:
        self._previsoes = banco["previsoes"]

    def da_hora(self, porto_id: str, hora: datetime, fonte: Fonte) -> Documento | None:
        previsao = self._previsoes.find_one({"porto_id": porto_id, "hora": hora})
        return previsao and previsao[fonte.lower()]

    def desde(self, porto_id: str, hora: datetime, fonte: Fonte) -> dict[datetime, Documento]:
        """O dado de cada hora, a partir da informada."""
        campo = fonte.lower()
        previsoes = self._previsoes.find(
            {"porto_id": porto_id, "hora": {"$gte": hora}, campo: {"$ne": None}}
        )
        return {previsao["hora"]: previsao[campo] for previsao in previsoes}

    def gravar(
        self,
        porto_id: str,
        fonte: Fonte,
        horas: dict[datetime, dict[str, float]],
        obtido_em: datetime,
    ) -> None:
        outra = Fonte.MARE if fonte == Fonte.CLIMA else Fonte.CLIMA
        self._previsoes.bulk_write(
            [
                UpdateOne(
                    {"porto_id": porto_id, "hora": hora},
                    {
                        "$set": {fonte.lower(): {**dados, "obtido_em": obtido_em}},
                        "$setOnInsert": {outra.lower(): None},
                    },
                    upsert=True,
                )
                for hora, dados in horas.items()
            ],
            ordered=False,
        )
