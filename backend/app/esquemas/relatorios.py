from datetime import date, datetime
from typing import Annotated, Self

from pydantic import BaseModel, Field, model_validator

from app.dominio.relatorio import SituacaoDoRelatorio
from app.esquemas.comum import Entrada, IdDoBanco, IdRecebido

# O Excel não representa datas antes de 1900, e a API soma um dia à última
Dia = Annotated[date, Field(ge=date(1900, 1, 1), le=date(2100, 12, 31))]


class RelatorioEntrada(Entrada):
    """Dias da chegada dos navios, no horário de Brasília. Os dois entram no relatório."""

    de: Dia
    ate: Dia

    @model_validator(mode="after")
    def _conferir_periodo(self) -> Self:
        if self.ate < self.de:
            raise ValueError("o fim do período vem antes do início")
        return self


class VistosEntrada(Entrada):
    ids: list[IdRecebido] = Field(max_length=100)


class RelatorioSaida(BaseModel):
    id: IdDoBanco = Field(validation_alias="_id")
    porto_nome: str
    de: date
    ate: date
    situacao: SituacaoDoRelatorio
    pedido_em: datetime
    concluido_em: datetime | None = None
    navios: int | None = None
    motivo_da_falha: str | None = None
    visto: bool


class RelatoriosSaida(BaseModel):
    disponivel: bool = Field(description="Falso se a API não tiver uma fila configurada")
    relatorios: list[RelatorioSaida]
