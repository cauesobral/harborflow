"""Situação da leitura das listas publicadas pelos portos."""

from datetime import datetime

from pydantic import BaseModel, Field


class ImportacaoSaida(BaseModel):
    disponivel: bool = Field(description="Se o porto publica uma lista que a API sabe ler")
    atualizada_em: datetime | None = Field(description="Nula se ainda não deu certo")
    importou: bool = Field(description="Se este pedido trouxe dados novos")
    falhou: bool = Field(description="Se a última tentativa falhou e os dados são os anteriores")
