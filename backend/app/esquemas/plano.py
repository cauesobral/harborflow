"""Previsão de uso dos berços e simulação de atrasos."""

from datetime import datetime
from typing import Self

from pydantic import BaseModel, Field, model_validator

from app.dominio.plano import MotivoSemBerco
from app.esquemas.comum import Entrada, IdRecebido


class OcupacaoPrevista(BaseModel):
    escala_id: str
    navio: str
    inicio: datetime | None = Field(description="Nula se o porto não informou a hora")
    fim: datetime
    atracado: bool


class BercoNoPlano(BaseModel):
    id: str
    identificador: str
    em_manutencao: bool
    ocupacoes: list[OcupacaoPrevista]


class NavioSemBerco(BaseModel):
    escala_id: str
    navio: str
    motivo: MotivoSemBerco


class PlanoSaida(BaseModel):
    """Previsão que não conta com vento, chuva nem maré."""

    calculado_em: datetime
    bercos: list[BercoNoPlano]
    sem_berco: list[NavioSemBerco] = Field(description="Navios que nenhum berço em uso comporta")


class ConsultaDaSimulacao(Entrada):
    """A demurrage depende do contrato: sem a estadia e o valor por dia, não há custo a calcular."""

    escala_id: IdRecebido
    atraso_h: float = Field(gt=0, le=720)
    estadia_h: float | None = Field(
        None, ge=0, le=8760, description="Tempo combinado, contado da chegada à saída do navio"
    )
    demurrage_por_dia: float | None = Field(None, gt=0, le=1e12, description="Na moeda do contrato")

    @model_validator(mode="after")
    def _conferir_contrato(self) -> Self:
        if (self.estadia_h is None) != (self.demurrage_por_dia is None):
            raise ValueError("informe a estadia e o valor por dia juntos")
        return self


class ImpactoSaida(BaseModel):
    escala_id: str
    navio: str
    berco_antes: str
    berco_depois: str
    entrada_antes: datetime | None
    entrada_depois: datetime | None
    atraso_h: float = Field(description="Na saída; negativo para quem sai mais cedo")
    demurrage: float | None = Field(
        description="Custo a mais; nulo sem contrato ou em porta-contêineres, que não têm estadia"
    )


class CenarioSaida(BaseModel):
    outros_atrasados: int = Field(description="Navios que o atraso arrasta, sem contar o próprio")
    atraso_total_h: float = Field(description="Soma de todos os navios")
    demurrage: float | None
    plano: PlanoSaida
    impactos: list[ImpactoSaida] = Field(description="Só os navios que mudam de hora ou de berço")


class SimulacaoSaida(BaseModel):
    nova_chegada: datetime | None = Field(description="Só para o navio que ainda não chegou")
    mantido: CenarioSaida = Field(description="Cada navio no berço e na ordem em que já estava")
    ajustado: CenarioSaida | None = Field(
        description="Nulo quando mudar a ordem ou os berços não melhora"
    )
