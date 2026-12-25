"""A passagem de um navio pelo porto: o que entra pelo site e o que a API devolve."""

from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    PlainSerializer,
    model_validator,
)

from app.dominio.escala import Anuente, SituacaoDaEscala, TipoCarga, TipoDeAtracacao, imo_valido
from app.dominio.movimentacao import Evento
from app.dominio.risco import Fonte, StatusDeRisco
from app.esquemas.comum import EntradaDeCadastro, IdDoBanco, Instante, Positivo, Texto
from app.esquemas.movimentacao import (
    AtracacaoSaida,
    ManobraSaida,
    ProdutividadeSaida,
    RegistroSaida,
    TemposSaida,
)

# O MongoDB guarda listas, não conjuntos
Anuencias = Annotated[set[Anuente], PlainSerializer(sorted, return_type=list[Anuente])]


def _conferir_imo(imo: str) -> str:
    if not imo_valido(imo):
        raise ValueError("número IMO inválido")
    return imo


class Navio(EntradaDeCadastro):
    nome: Texto
    comprimento_m: Positivo
    capacidade: Positivo | None = Field(
        None, description="Sem ela, o navio pode esperar e chegar, mas não atracar"
    )
    imo: Annotated[str, AfterValidator(_conferir_imo)] | None = Field(
        None, description="Sete dígitos que identificam o casco, mesmo que o navio mude de nome"
    )
    boca_m: Positivo | None = Field(None, description="Largura do navio")
    arqueacao_bruta: Positivo | None = Field(
        None, description="Volume interno do navio; define quantos rebocadores a manobra pede"
    )


class NavioSaida(BaseModel):
    """O porto pode publicar um navio atracado sem informar as medidas dele."""

    nome: str
    comprimento_m: float | None
    capacidade: float | None = None
    imo: str | None = None
    boca_m: float | None = None
    arqueacao_bruta: float | None = None


class Carga(EntradaDeCadastro):
    """Volume em unidades para contêineres e em toneladas para as outras cargas."""

    tipo: TipoCarga
    volume: Positivo
    origem: str = Field("", max_length=100)
    destino: str = Field("", max_length=100)


class CargaSaida(BaseModel):
    """Sem os limites da entrada: um dado fora deles não pode derrubar a tela inteira."""

    tipo: TipoCarga
    volume: float
    origem: str
    destino: str


class EscalaEntrada(EntradaDeCadastro):
    """Com `chegou_em`, o navio entra na fila; só com a previsão, fica entre os esperados."""

    navio: Navio
    carga: Carga
    calado_m: Positivo
    tipo_de_atracacao: TipoDeAtracacao = TipoDeAtracacao.SEQUENCIAL
    anuencias: Anuencias = Field(set(), description="Órgãos que já liberaram o navio")
    chegada_prevista: Instante | None = None
    chegou_em: Instante | None = None

    @model_validator(mode="after")
    def _conferir_chegada(self) -> Self:
        if self.chegada_prevista is None and self.chegou_em is None:
            raise ValueError("informe a chegada ou a previsão de chegada")
        return self


class EscalaAlteracao(EntradaDeCadastro):
    """Só os campos informados mudam. `navio` e `carga` são substituídos por inteiro."""

    navio: Navio | None = None
    carga: Carga | None = None
    calado_m: Positivo | None = None
    tipo_de_atracacao: TipoDeAtracacao | None = None
    anuencias: Anuencias | None = None
    chegada_prevista: Instante | None = None
    situacao: Literal[SituacaoDaEscala.CANCELADA] | None = None


class CargaAnunciada(BaseModel):
    tipo: TipoCarga
    volume: float
    volume_estimado: bool


class DiferencasSaida(BaseModel):
    """O que o porto informa de diferente do que está na escala. Nulo se for igual."""

    chegada_prevista: datetime | None = None
    calado_m: float | None = None
    carga: CargaAnunciada | None = None


class AnuncioSaida(BaseModel):
    """O que veio das listas publicadas pelo porto."""

    mercadorias: str
    berco: str | None = Field(description="Berço ou terminal que o porto indica")
    diferencas: DiferencasSaida


class EscalaSaida(BaseModel):
    id: IdDoBanco = Field(validation_alias="_id")
    navio: NavioSaida
    carga: CargaSaida
    volume_estimado: bool = Field(
        description="Se a quantidade de contêineres foi calculada pelo peso que o porto informa"
    )
    calado_m: float | None = Field(description="Nulo se o porto não informou")
    tipo_de_atracacao: TipoDeAtracacao = TipoDeAtracacao.SEQUENCIAL
    anuencias: list[Anuente]
    chegada_prevista: datetime | None = None
    atraso_da_chegada_h: float | None = Field(
        description="Horas desde a chegada prevista, se ela já venceu e o navio não chegou"
    )
    chegou_em: datetime | None = Field(None, description="Nula se ninguém a informou")
    na_fila_desde: datetime | None = Field(None, description="Preenchido se perdeu a vez")
    situacao: SituacaoDaEscala
    atracacao: AtracacaoSaida | None = None
    atracacoes_anteriores: list[AtracacaoSaida] = Field(
        [], description="Berços por onde o navio já passou nesta escala"
    )
    registros: list[RegistroSaida] = []
    proximos_eventos: list[Evento] = Field(description="O que pode ser registrado agora")
    tempos: TemposSaida
    produtividade: ProdutividadeSaida | None = Field(description="Nula sem operação ou sem prancha")
    manobra_minima: ManobraSaida
    a_completar: bool = Field(description="Se faltam dados do navio, sem os quais ele não atraca")
    anuncio: AnuncioSaida | None = Field(description="Nulo em quem foi incluído à mão")


class EscalaAtracada(EscalaSaida):
    bercos_livres: list[str] = Field(description="Berços livres para onde poderia mudar")


class EscalaNaFila(EscalaSaida):
    risco: StatusDeRisco
    bloqueios: list[Fonte] = Field(description="O que impede atracar agora")
    cabe_no_porto: bool = Field(
        description="Se algum berço aceita a carga e o comprimento, livre ou não"
    )
    bercos_livres: list[str] = Field(description="Berços livres que aceitam este navio")
    anuencias_pendentes: list[Anuente] = Field(description="Impedem a atracação até serem dadas")
    exige_motivo_em: list[str] = Field(
        description="Berços livres em que este navio passaria à frente de outro que pode atracar"
    )
    tempo_estimado_h: float
