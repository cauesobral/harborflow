"""Cadastro dos berços e a ocupação de cada um."""

from typing import Annotated

from pydantic import BaseModel, Field

from app.dominio.escala import TipoCarga
from app.esquemas.comum import EntradaDeCadastro, IdDoBanco, Positivo, Texto
from app.esquemas.escalas import EscalaAtracada

TiposDeCarga = Annotated[set[TipoCarga], Field(min_length=1)]
# Uma prancha quase nula levaria o prazo da operação para além do que uma data alcança
Pranchas = dict[TipoCarga, Annotated[Positivo, Field(ge=1)]]


class BercoEntrada(EntradaDeCadastro):
    identificador: Texto
    comprimento_max_m: Positivo | None = Field(None, description="Vazio se não há limite informado")
    calado_max_m: Positivo | None = Field(
        None, description="No nível de redução; vazio se só o canal limita"
    )
    tipos_carga: TiposDeCarga
    pranchas_minimas: Pranchas = Field({}, description="Volume mínimo por dia, em cada carga")
    em_manutencao: bool = False


class BercoAlteracao(EntradaDeCadastro):
    """Só os campos informados mudam."""

    identificador: Texto | None = None
    comprimento_max_m: Positivo | None = None
    calado_max_m: Positivo | None = None
    tipos_carga: TiposDeCarga | None = None
    pranchas_minimas: Pranchas | None = None
    em_manutencao: bool | None = None


class BercoSaida(BaseModel):
    id: IdDoBanco = Field(validation_alias="_id")
    identificador: str
    comprimento_max_m: float | None = None
    calado_max_m: float | None = None
    tipos_carga: list[TipoCarga]
    pranchas_minimas: dict[TipoCarga, float] = {}
    em_manutencao: bool


class BercoComEscala(BercoSaida):
    ocupado_por: str | None = Field(
        None, description="Navio sem carga a operar, como o de passageiros, que está no berço"
    )
    escala: EscalaAtracada | None = Field(description="Navio atracado agora")
