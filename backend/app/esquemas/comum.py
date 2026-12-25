from datetime import UTC, datetime
from typing import Annotated

from bson import ObjectId
from fastapi import Query
from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainValidator,
    WithJsonSchema,
)

# Fora destes limites, as contas com datas estouram, e um só navio derrubaria o plano do porto
MEDIDA_MAX = 1_000_000
PRIMEIRO_INSTANTE = datetime(1900, 1, 1, tzinfo=UTC)
ULTIMO_INSTANTE = datetime(2101, 1, 1, tzinfo=UTC)


def _ler_id(valor: object) -> ObjectId:
    if not isinstance(valor, str) or not ObjectId.is_valid(valor):
        raise ValueError("identificador inválido")
    return ObjectId(valor)


def _conferir_instante(instante: datetime) -> datetime:
    if not PRIMEIRO_INSTANTE <= instante <= ULTIMO_INSTANTE:
        raise ValueError("data fora do período aceito")
    return instante


IdDoBanco = Annotated[
    str, BeforeValidator(lambda valor: str(valor) if isinstance(valor, ObjectId) else valor)
]
"""ObjectId na saída, escrito como texto no JSON."""

IdRecebido = Annotated[ObjectId, PlainValidator(_ler_id), WithJsonSchema({"type": "string"})]
"""Texto recebido na URL, convertido em ObjectId."""

Texto = Annotated[str, Field(min_length=1, max_length=100)]
Positivo = Annotated[float, Field(gt=0, le=MEDIDA_MAX, allow_inf_nan=False)]
Instante = Annotated[AwareDatetime, AfterValidator(_conferir_instante)]
"""Data e hora recebidas, sempre com o fuso."""

Pagina = Annotated[int, Query(ge=1, le=10_000)]
Limite = Annotated[int, Query(ge=1, le=100)]


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EntradaDeCadastro(Entrada):
    model_config = ConfigDict(str_strip_whitespace=True)
