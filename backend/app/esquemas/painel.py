"""O porto agora, em uma consulta só."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.dominio.escala import TipoCarga
from app.dominio.impedimentos import Impedimento
from app.dominio.politicas import NomeDaPolitica
from app.esquemas.bercos import BercoComEscala
from app.esquemas.escalas import EscalaNaFila, EscalaSaida
from app.esquemas.portos import PortoSaida

Nivel = Literal["BAIXO", "MEDIO", "ALTO"]


class SugestaoSaida(BaseModel):
    escala_id: str
    navio: str
    berco_id: str
    berco: str
    politica: NomeDaPolitica


class ImpedimentoNaFila(BaseModel):
    tipo: Impedimento
    navios: int = Field(description="Quantos da fila o têm; um navio pode ter vários")


class NavioMaisPerto(BaseModel):
    escala_id: str
    navio: str
    faltas: list[Impedimento]
    berco: str | None = Field(description="Berço livre que o aceita, se já houver")


class SemSugestaoSaida(BaseModel):
    impedimentos: list[ImpedimentoNaFila]
    mais_perto: NavioMaisPerto | None = Field(
        description="O navio a que faltam menos coisas; no empate, o primeiro da fila"
    )


class ClimaSaida(BaseModel):
    vento_ms: float
    chuva_mm: float
    cargas_paradas: list[TipoCarga] = Field(description="Cargas que a chuva impede de operar")
    nivel: Nivel
    obtido_em: datetime


class MareSaida(BaseModel):
    altura_m: float = Field(description="Acima do nível de redução, a referência das cartas")
    profundidade_disponivel_m: float
    calado_maximo_m: float = Field(description="Maior calado que passa agora com a folga mínima")
    nivel: Nivel
    obtido_em: datetime


class PainelSaida(BaseModel):
    """`clima` ou `mare` nulos significam previsão indisponível: o risco não foi avaliado."""

    porto: PortoSaida
    clima: ClimaSaida | None
    mare: MareSaida | None
    esperadas: list[EscalaSaida]
    fila: list[EscalaNaFila]
    bercos: list[BercoComEscala]
    sugestao: SugestaoSaida | None
    sem_sugestao: SemSugestaoSaida | None = Field(
        description="Por que ninguém da fila pode atracar. Nulo com sugestão ou com a fila vazia"
    )
