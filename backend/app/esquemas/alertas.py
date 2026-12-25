from datetime import datetime

from pydantic import BaseModel, Field

from app.dominio.alertas import LimiteDeCalado


class Alerta(BaseModel):
    id: str = Field(description="Continua o mesmo enquanto o problema for o mesmo")
    escala_id: str
    navio: str


class ConflitoSaida(Alerta):
    berco: str
    chegada: datetime
    ocupante: str
    ocupante_sai_em: datetime
    espera_h: float = Field(description="Da chegada até poder atracar")


class CaladoSaida(Alerta):
    calado_m: float
    maximo_m: float = Field(
        description="Na hora da chegada ou, sem hora em que passe, na maré mais alta da previsão"
    )
    limitado_por: LimiteDeCalado
    passa_em: datetime | None = Field(
        description="Próxima hora com maré suficiente; nulo se não houver na previsão"
    )


class ChegadaSaida(Alerta):
    de: datetime
    para: datetime
    aplicada: bool = Field(
        description="Falso se só o porto informa a nova data e a do operador foi mantida"
    )
    arrastados: int = Field(description="Outros navios que saem mais tarde por causa da mudança")


class AlertasSaida(BaseModel):
    """Do mais próximo ao mais distante, em cada lista."""

    conflitos: list[ConflitoSaida] = Field(description="No máximo um por berço")
    calados: list[CaladoSaida]
    chegadas: list[ChegadaSaida]
