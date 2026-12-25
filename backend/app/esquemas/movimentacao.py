"""Atracação, eventos do navio e o que se mede a partir deles."""

from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.dominio.movimentacao import Evento
from app.dominio.operacao import MotivoDaParada
from app.dominio.politicas import NomeDaPolitica
from app.esquemas.comum import Entrada, EntradaDeCadastro, IdDoBanco, IdRecebido, Texto

Quantidade = Annotated[int, Field(ge=0, le=20)]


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
