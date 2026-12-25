"""Consulta do histórico, com os navios dos dados abertos."""

from datetime import date
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.dominio.escala import SituacaoDaEscala, TipoCarga
from app.esquemas.comum import Entrada, IdDoBanco, IdRecebido, Texto
from app.esquemas.escalas import EscalaSaida
from app.esquemas.movimentacao import AtracacaoSaida

SituacaoDepoisDaChegada = Literal[
    SituacaoDaEscala.NA_FILA,
    SituacaoDaEscala.ATRACADA,
    SituacaoDaEscala.CONCLUIDA,
    SituacaoDaEscala.CANCELADA,
]


class CargaDoHistorico(BaseModel):
    """O que os dados abertos não trazem fica nulo."""

    tipo: TipoCarga | None
    volume: float | None
    origem: str = ""
    destino: str = ""


class AtracacaoDoHistorico(AtracacaoSaida):
    # Os `ignore` são porque a classe-mãe não aceita nulos nestes campos
    berco_id: IdDoBanco | None = Field(  # type: ignore[assignment]
        description="Nulo se o berço não está no cadastro"
    )
    berco_identificador: str | None = Field(  # type: ignore[assignment]
        description="Nulo se nenhuma fonte o informou"
    )


class EscalaDoHistorico(EscalaSaida):
    """Como as outras, mas os navios importados dos dados abertos podem não ter carga e berço."""

    carga: CargaDoHistorico  # type: ignore[assignment]
    atracacao: AtracacaoDoHistorico | None = None
    atracacoes_anteriores: list[AtracacaoDoHistorico] = Field([])  # type: ignore[assignment]
    do_historico: bool = Field(description="Se veio dos dados abertos, e não do acompanhamento")


class ConsultaDoHistorico(Entrada):
    """Cada lista aceita vários valores; vazia, não filtra."""

    situacao: list[SituacaoDepoisDaChegada] = Field([])
    navio: list[Texto] = Field([], max_length=100)
    carga: list[TipoCarga] = Field([])
    berco: list[IdRecebido] = Field(
        [], max_length=100, description="Inclui os berços por onde o navio só passou"
    )
    de: AwareDatetime | None = Field(None, description="Chegada a partir deste instante")
    ate: AwareDatetime | None = Field(None, description="Chegada antes deste instante")
    pagina: int = Field(1, ge=1, le=10_000)
    limite: int = Field(50, ge=1, le=100)


class HistoricoSaida(BaseModel):
    total: int = Field(description="Navios que atendem aos filtros, em todas as páginas")
    escalas: list[EscalaDoHistorico]


class BercoDoFiltro(BaseModel):
    id: IdDoBanco = Field(validation_alias="_id")
    identificador: str


class CoberturaSaida(BaseModel):
    """Os dias com todas as chegadas. Fora deles, faltam navios."""

    model_config = ConfigDict(from_attributes=True)

    acompanhado_desde: date | None = Field(description="Primeira leitura das listas do porto")
    historico_de: date | None = Field(description="Início do que veio dos dados abertos")
    historico_ate: date | None


class OpcoesDoHistorico(BaseModel):
    navios: list[str]
    bercos: list[BercoDoFiltro]
    cobertura: CoberturaSaida
