from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    model_validator,
)

from app.dominio.escala import (
    Anuente,
    SituacaoDaEscala,
    TipoCarga,
    TipoDeAtracacao,
    imo_valido,
)
from app.dominio.movimentacao import Evento
from app.dominio.operacao import MotivoDaParada
from app.dominio.politicas import NomeDaPolitica
from app.dominio.risco import Fonte, StatusDeRisco
from app.esquemas.comum import Entrada, EntradaDeCadastro, IdDoBanco, IdRecebido, Positivo, Texto

Nivel = Literal["BAIXO", "MEDIO", "ALTO"]
# O MongoDB guarda listas, não conjuntos
Anuencias = Annotated[set[Anuente], PlainSerializer(sorted, return_type=list[Anuente])]
TiposDeCarga = Annotated[set[TipoCarga], Field(min_length=1)]

Pranchas = dict[TipoCarga, Positivo]
SituacaoDepoisDaChegada = Literal[
    SituacaoDaEscala.NA_FILA,
    SituacaoDaEscala.ATRACADA,
    SituacaoDaEscala.CONCLUIDA,
    SituacaoDaEscala.CANCELADA,
]
Quantidade = Annotated[int, Field(ge=0, le=20)]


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


class EscalaEntrada(EntradaDeCadastro):
    """Com `chegou_em`, o navio entra na fila; só com a previsão, fica entre os esperados."""

    navio: Navio
    carga: Carga
    calado_m: Positivo
    tipo_de_atracacao: TipoDeAtracacao = TipoDeAtracacao.SEQUENCIAL
    anuencias: Anuencias = Field(set(), description="Órgãos que já liberaram o navio")
    chegada_prevista: AwareDatetime | None = None
    chegou_em: AwareDatetime | None = None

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
    chegada_prevista: AwareDatetime | None = None
    situacao: Literal[SituacaoDaEscala.CANCELADA] | None = None


class ManobraEntrada(EntradaDeCadastro):
    berco_id: IdRecebido
    ocorrido_em: AwareDatetime | None = Field(None, description="Hora real; vazio significa agora")
    praticos: Quantidade | None = None
    rebocadores: Quantidade | None = None


class MudancaEntrada(ManobraEntrada):
    motivo: Texto


class AtracacaoEntrada(ManobraEntrada):
    escala_id: IdRecebido
    politica: NomeDaPolitica | None = Field(
        None, description="Política que sugeriu a atracação; vazio se foi escolha do operador"
    )
    motivo: Texto | None = Field(None, description="Obrigatório para atracar fora da ordem")


class EventoEntrada(Entrada):
    """A atracação e a mudança de berço têm rotas próprias, porque dependem do berço."""

    evento: Literal[
        Evento.CHEGADA,
        Evento.PERDA_DA_VEZ,
        Evento.INICIO_DA_OPERACAO,
        Evento.PARADA,
        Evento.RETOMADA,
        Evento.FIM_DA_OPERACAO,
        Evento.DESATRACACAO,
    ]
    ocorrido_em: AwareDatetime | None = Field(None, description="Hora real; vazio significa agora")
    motivo: Texto | None = Field(None, description="Obrigatório na perda da vez")
    motivo_da_parada: MotivoDaParada | None = Field(None, description="Obrigatório na parada")

    @model_validator(mode="after")
    def _conferir_motivo(self) -> Self:
        if self.evento == Evento.PERDA_DA_VEZ and self.motivo is None:
            raise ValueError("informe o motivo da perda da vez")
        if self.evento == Evento.PARADA and self.motivo_da_parada is None:
            raise ValueError("informe o motivo da parada")
        return self


class CorrecaoEntrada(EntradaDeCadastro):
    ocorrido_em: AwareDatetime
    motivo: Texto


class ParadaSaida(BaseModel):
    motivo: MotivoDaParada
    inicio: datetime
    fim: datetime | None


class AtracacaoSaida(BaseModel):
    berco_id: IdDoBanco
    berco_identificador: str
    inicio: datetime | None = Field(description="Nula se o porto não informou a hora")
    operacao_inicio: datetime | None = None
    operacao_fim: datetime | None = None
    fim: datetime | None
    operador_id: IdDoBanco | None = Field(description="Nulo no que veio da lista do porto")
    politica: NomeDaPolitica | None
    paradas: list[ParadaSaida] = []
    praticos: int | None = None
    rebocadores: int | None = None


class RegistroSaida(BaseModel):
    evento: Evento
    ocorrido_em: datetime
    registrado_em: datetime
    corrige: datetime | None = Field(description="Horário substituído, se for uma correção")
    motivo: str | None
    informado_pelo_porto: bool = Field(description="Se veio da lista do porto, e não de alguém")


class TemposSaida(BaseModel):
    """Tempos da metodologia da ANTAQ, em horas. Nulos até a etapa terminar."""

    model_config = ConfigDict(from_attributes=True)

    espera_para_atracar_h: float | None
    espera_para_operar_h: float | None
    operacao_h: float | None
    espera_para_sair_h: float | None
    atracado_h: float | None
    estadia_h: float | None


class ProdutividadeSaida(BaseModel):
    """Ritmo da operação diante da prancha mínima do berço. Horas excludentes não contam."""

    model_config = ConfigDict(from_attributes=True)

    minima_por_dia: float
    realizada_por_dia: float | None = Field(description="Nula até o fim da operação")
    prazo: datetime | None = Field(description="Até quando terminar para cumprir a mínima")
    abaixo_da_minima: bool


class ManobraSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    praticos: int
    rebocadores: int | None = Field(description="Nulo sem a arqueação bruta do navio")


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


class ImportacaoSaida(BaseModel):
    disponivel: bool = Field(description="Se o porto publica uma lista que a API sabe ler")
    atualizada_em: datetime | None = Field(description="Nula se ainda não deu certo")
    importou: bool = Field(description="Se este pedido trouxe dados novos")
    falhou: bool = Field(description="Se a última tentativa falhou e os dados são os anteriores")


class EscalaSaida(BaseModel):
    id: IdDoBanco = Field(validation_alias="_id")
    navio: NavioSaida
    carga: Carga
    volume_estimado: bool = Field(
        description="Se a quantidade de contêineres foi calculada pelo peso que o porto informa"
    )
    calado_m: float | None = Field(description="Nulo se o porto não informou")
    tipo_de_atracacao: TipoDeAtracacao = TipoDeAtracacao.SEQUENCIAL
    anuencias: list[Anuente]
    chegada_prevista: datetime | None = None
    chegou_em: datetime | None = None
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


class CargaDoHistorico(BaseModel):
    """O que os dados abertos não trazem fica nulo."""

    tipo: TipoCarga | None
    volume: float | None
    origem: str = ""
    destino: str = ""


class AtracacaoDoHistorico(AtracacaoSaida):
    berco_id: IdDoBanco | None = Field(description="Nulo se o berço não está no cadastro")
    berco_identificador: str | None = Field(description="Nulo se nenhuma fonte o informou")


class EscalaDoHistorico(EscalaSaida):
    """Como as outras, mas os navios importados dos dados abertos podem não ter carga e berço."""

    carga: CargaDoHistorico
    atracacao: AtracacaoDoHistorico | None = None
    atracacoes_anteriores: list[AtracacaoDoHistorico] = []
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
    pranchas_minimas: Pranchas = {}
    em_manutencao: bool


class BercoComEscala(BercoSaida):
    ocupado_por: str | None = Field(
        None, description="Navio sem carga a operar, como o de passageiros, que está no berço"
    )
    escala: EscalaAtracada | None = Field(description="Navio atracado agora")


class Limites(EntradaDeCadastro):
    vento_critico_ms: Positivo = Field(description="A partir dele, nenhum navio atraca")
    chuva_critica_mm: Positivo = Field(
        description="Por hora. A partir dela, a operação de granel sólido para"
    )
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


class PlanoSaida(BaseModel):
    """Previsão que não conta com vento, chuva nem maré."""

    calculado_em: datetime
    bercos: list[BercoNoPlano]
    sem_berco: list[str] = Field(description="Navios que nenhum berço em uso comporta")


class ConsultaDaSimulacao(Entrada):
    """A demurrage depende do contrato: sem a estadia e o valor por dia, não há custo a calcular."""

    escala_id: IdRecebido
    atraso_h: float = Field(gt=0, le=720)
    estadia_h: float | None = Field(
        None, ge=0, le=8760, description="Tempo combinado, contado da chegada à saída do navio"
    )
    demurrage_por_dia: Positivo | None = Field(None, description="Na moeda do contrato")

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
