from typing import Annotated

from bson import ObjectId
from pydantic import AfterValidator, BeforeValidator, WithJsonSchema


def _ler_id(valor: str) -> ObjectId:
    if not ObjectId.is_valid(valor):
        raise ValueError("identificador inválido")
    return ObjectId(valor)


IdDoBanco = Annotated[
    str, BeforeValidator(lambda valor: str(valor) if isinstance(valor, ObjectId) else valor)
]
"""ObjectId na saída, escrito como texto no JSON."""

IdRecebido = Annotated[str, AfterValidator(_ler_id), WithJsonSchema({"type": "string"})]
"""Texto recebido na URL, convertido em ObjectId."""
