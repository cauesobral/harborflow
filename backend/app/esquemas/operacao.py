from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.dominio.escala import SituacaoDaEscala, TipoCarga
from app.dominio.politicas import NomeDaPolitica
from app.dominio.risco import Fonte, StatusDeRisco
from app.esquemas.comum import EntradaDeCadastro, IdDoBanco, IdRecebido, Positivo, Texto

Nivel = Literal["BAIXO", "MEDIO", "ALTO"]
TiposDeCarga = Annotated[set[TipoCarga], Field(min_length=1)]


class Navio(EntradaDeCadastro):
    nome: Texto
    comprimento_m: Positivo
    capacidade: Positivo


class Carga(EntradaDeCadastro):
    """Volume em unidades para contêineres e em toneladas para granel e petróleo."""

    tipo: TipoCarga
    volume: Positivo
    origem: str = Field("", max_length=100)
    destino: str = Field("", max_length=100)


class EscalaEntrada(EntradaDeCadastro):
    navio: Navio
    carga: Carga
    calado_m: Positivo


class EscalaAlteracao(EntradaDeCadastro):
    """Só os campos informados mudam. `navio` e `carga` são substituídos por inteiro."""

    navio: Navio | None = None
    carga: Carga | None = None
    calado_m: Positivo | None = None
    situacao: Literal[SituacaoDaEscala.CANCELADA] | None = None


class AtracacaoEntrada(EntradaDeCadastro):
    escala_id: IdRecebido
    berco_id: IdRecebido
    politica: NomeDaPolitica | None = Field(
        None, description="Política que sugeriu a atracação; vazio se foi escolha do operador"
    )


class AtracacaoSaida(BaseModel):
    berco_id: IdDoBanco
    berco_identificador: str
    inicio: datetime
    fim: datetime | None
    operador_id: IdDoBanco
    politica: NomeDaPolitica | None


class EscalaSaida(BaseModel):
    id: IdDoBanco = Field(validation_alias="_id")
    navio: Navio
    carga: Carga
    calado_m: float
    chegou_em: datetime
    situacao: SituacaoDaEscala
    atracacao: AtracacaoSaida | None = None


class EscalaNaFila(EscalaSaida):
    risco: StatusDeRisco
    bloqueios: list[Fonte] = Field(description="O que impede atracar agora")
    cabe_no_porto: bool = Field(
        description="Se algum berço aceita a carga e o comprimento, livre ou não"
    )
    bercos_livres: list[str] = Field(description="Berços livres que aceitam este navio")
    tempo_estimado_h: float


class TurnoSaida(BaseModel):
    bercos_liberados: int


class BercoEntrada(EntradaDeCadastro):
    identificador: Texto
    comprimento_max_m: Positivo
    tipos_carga: TiposDeCarga
    em_manutencao: bool = False


class BercoAlteracao(EntradaDeCadastro):
    """Só os campos informados mudam."""

    identificador: Texto | None = None
    comprimento_max_m: Positivo | None = None
    tipos_carga: TiposDeCarga | None = None
    em_manutencao: bool | None = None


class BercoSaida(BaseModel):
    id: IdDoBanco = Field(validation_alias="_id")
    identificador: str
    comprimento_max_m: float
    tipos_carga: list[TipoCarga]
    em_manutencao: bool


class BercoComEscala(BercoSaida):
    escala: EscalaSaida | None = Field(description="Navio atracado agora")


class Limites(EntradaDeCadastro):
    vento_critico_ms: Positivo
    chuva_critica_mm: Positivo
    mare_minima_m: float = Field(allow_inf_nan=False)


class ConfiguracaoEntrada(EntradaDeCadastro):
    """Só os campos informados mudam. `limites` é substituído por inteiro."""

    limites: Limites | None = None
    politica_padrao: NomeDaPolitica | None = None


class PortoSaida(BaseModel):
    id: str = Field(validation_alias="_id")
    nome: str
    latitude: float
    longitude: float
    profundidade_canal_m: float
    limites: Limites
    politica_padrao: NomeDaPolitica


class SugestaoSaida(BaseModel):
    escala_id: str
    navio: str
    berco_id: str
    berco: str
    politica: NomeDaPolitica


class ClimaSaida(BaseModel):
    vento_ms: float
    chuva_mm: float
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
    fila: list[EscalaNaFila]
    bercos: list[BercoComEscala]
    sugestao: SugestaoSaida | None
