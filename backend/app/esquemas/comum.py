from typing import Annotated

from bson import ObjectId
from fastapi import Query
from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainValidator,
    WithJsonSchema,
)


def _ler_id(valor: object) -> ObjectId:
    if not isinstance(valor, str) or not ObjectId.is_valid(valor):
        raise ValueError("identificador inválido")
    return ObjectId(valor)


IdDoBanco = Annotated[
    str, BeforeValidator(lambda valor: str(valor) if isinstance(valor, ObjectId) else valor)
]
"""ObjectId na saída, escrito como texto no JSON."""

IdRecebido = Annotated[ObjectId, PlainValidator(_ler_id), WithJsonSchema({"type": "string"})]
"""Texto recebido na URL, convertido em ObjectId."""

Texto = Annotated[str, Field(min_length=1, max_length=100)]
Positivo = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Pagina = Annotated[int, Query(ge=1, le=10_000)]
Limite = Annotated[int, Query(ge=1, le=100)]


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EntradaDeCadastro(Entrada):
    model_config = ConfigDict(str_strip_whitespace=True)
