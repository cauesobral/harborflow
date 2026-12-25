from datetime import datetime

from pydantic import BaseModel, Field

from app.dominio.situacao import Componente, Estado


class ComponenteSaida(BaseModel):
    componente: Componente
    estado: Estado
    atualizado_em: datetime | None = Field(
        description="De quando são os dados, nos componentes que buscam dados fora"
    )


class SituacaoSaida(BaseModel):
    estado: Estado = Field(description="Só o banco deixa o sistema inteiro fora do ar")
    verificada_em: datetime
    componentes: list[ComponenteSaida]
