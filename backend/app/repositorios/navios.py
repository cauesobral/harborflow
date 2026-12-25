from collections.abc import Collection
from datetime import datetime
from typing import Any

from pymongo import UpdateOne
from pymongo.database import Database

from app.banco import Documento
from app.dominio.anuncio import Anuncio


class RepositorioDeNavios:
    """Cadastro dos navios pelo número IMO, comum a todos os portos."""

    def __init__(self, banco: Database[Documento]) -> None:
        self._navios = banco["navios"]

    def por_imos(self, imos: Collection[str]) -> dict[str, Documento]:
        return {navio["_id"]: navio for navio in self._navios.find({"_id": {"$in": list(imos)}})}

    def completar(self, anuncios: Collection[Anuncio], agora: datetime) -> None:
        """Cadastra os navios novos e, nos conhecidos, só preenche o que falta."""

        def se_faltar(campo: str, valor: Any) -> Documento:
            # `$literal`: um nome começado por `$` seria lido como referência a um campo
            return {"$ifNull": [f"${campo}", {"$literal": valor}]}

        self._navios.bulk_write(
            [
                UpdateOne(
                    {"_id": anuncio.imo},
                    [
                        {
                            "$set": {
                                "nome": se_faltar("nome", anuncio.nome),
                                "comprimento_m": se_faltar("comprimento_m", anuncio.comprimento_m),
                                "capacidade": se_faltar("capacidade", anuncio.capacidade),
                                "bandeira": se_faltar("bandeira", anuncio.bandeira),
                                "cadastrado_em": se_faltar("cadastrado_em", agora),
                            }
                        }
                    ],
                    upsert=True,
                )
                for anuncio in anuncios
            ],
            ordered=False,
        )

    def corrigir(self, navio: Documento, agora: datetime) -> None:
        """Guarda o que o operador informou, que vale mais que o anunciado pelo porto."""
        dados = {campo: valor for campo, valor in navio.items() if valor is not None}
        imo = dados.pop("imo")
        self._navios.update_one(
            {"_id": imo}, {"$set": dados, "$setOnInsert": {"cadastrado_em": agora}}, upsert=True
        )
