"""Movimentação de uma escala: os fatos registrados com data e hora, da chegada à saída."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from itertools import pairwise

from app.dominio.escala import SituacaoDaEscala

# O relógio do computador de quem registra pode estar um pouco adiantado
TOLERANCIA = timedelta(minutes=5)


class Evento(StrEnum):
    CHEGADA = "CHEGADA"  # entrada na área de fundeio; define a posição na fila
    PERDA_DA_VEZ = "PERDA_DA_VEZ"  # recusou o berço ou mudou o pedido; vai para o fim da fila
    ATRACACAO = "ATRACACAO"
    MUDANCA_DE_BERCO = "MUDANCA_DE_BERCO"
    INICIO_DA_OPERACAO = "INICIO_DA_OPERACAO"
    PARADA = "PARADA"
    RETOMADA = "RETOMADA"
    FIM_DA_OPERACAO = "FIM_DA_OPERACAO"
    DESATRACACAO = "DESATRACACAO"


_NO_BERCO = (Evento.INICIO_DA_OPERACAO, Evento.MUDANCA_DE_BERCO, Evento.DESATRACACAO)
_NA_FILA = (Evento.ATRACACAO, Evento.PERDA_DA_VEZ)
_OPERANDO = (Evento.FIM_DA_OPERACAO, Evento.PARADA)
SEGUINTES: dict[Evento, tuple[Evento, ...]] = {
    Evento.CHEGADA: _NA_FILA,
    Evento.PERDA_DA_VEZ: _NA_FILA,
    # Um navio pode sair sem operar, por exemplo depois de só abastecer
    Evento.ATRACACAO: _NO_BERCO,
    Evento.MUDANCA_DE_BERCO: _NO_BERCO,
    Evento.INICIO_DA_OPERACAO: _OPERANDO,
    Evento.PARADA: (Evento.RETOMADA,),
    Evento.RETOMADA: _OPERANDO,
    Evento.FIM_DA_OPERACAO: (Evento.DESATRACACAO, Evento.MUDANCA_DE_BERCO),
    # Só quando o navio volta a fundear para atracar de novo; ao concluir, a escala termina
    Evento.DESATRACACAO: _NA_FILA,
}


class HorarioInvalido(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Marco:
    evento: Evento
    em: datetime


@dataclass(frozen=True, slots=True)
class Tempos:
    """Tempos da metodologia da ANTAQ, em horas. None enquanto a etapa não terminou."""

    espera_para_atracar_h: float | None = None
    espera_para_operar_h: float | None = None
    operacao_h: float | None = None
    espera_para_sair_h: float | None = None
    # O porto pode informar só parte dos horários: sem os da operação ou sem o da atracação
    atracado_sem_detalhe_h: float | None = None
    estadia_sem_detalhe_h: float | None = None
    chegada_conhecida: bool = True

    @property
    def atracado_h(self) -> float | None:
        return _somar(
            self.espera_para_operar_h,
            self.operacao_h,
            self.espera_para_sair_h,
            self.atracado_sem_detalhe_h,
        )

    @property
    def estadia_h(self) -> float | None:
        if not self.chegada_conhecida:
            return None
        return _somar(self.espera_para_atracar_h, self.atracado_h, self.estadia_sem_detalhe_h)


# Em que tempo entra o intervalo que começa em cada evento
ETAPAS: dict[Evento, str] = {
    Evento.CHEGADA: "espera_para_atracar_h",
    Evento.PERDA_DA_VEZ: "espera_para_atracar_h",
    Evento.ATRACACAO: "espera_para_operar_h",
    Evento.MUDANCA_DE_BERCO: "espera_para_operar_h",
    # O tempo de operação da ANTAQ inclui as paradas
    Evento.INICIO_DA_OPERACAO: "operacao_h",
    Evento.PARADA: "operacao_h",
    Evento.RETOMADA: "operacao_h",
    Evento.FIM_DA_OPERACAO: "espera_para_sair_h",
    Evento.DESATRACACAO: "espera_para_atracar_h",
}


@dataclass(frozen=True, slots=True)
class LinhaDoTempo:
    marcos: Sequence[Marco]

    def proximos(self, situacao: SituacaoDaEscala) -> tuple[Evento, ...]:
        if situacao == SituacaoDaEscala.ESPERADA:
            return (Evento.CHEGADA,)
        if situacao in (SituacaoDaEscala.CONCLUIDA, SituacaoDaEscala.CANCELADA):
            return ()
        if situacao == SituacaoDaEscala.NA_FILA:
            return _NA_FILA
        ultimo = self.marcos[-1].evento if self.marcos else None
        # Atracado sem que o porto tenha informado a hora
        if ultimo in (None, Evento.CHEGADA, Evento.PERDA_DA_VEZ, Evento.DESATRACACAO):
            return _NO_BERCO
        return SEGUINTES[ultimo]

    def conferir(self, em: datetime, agora: datetime) -> None:
        """Um evento novo não pode ser futuro nem anterior ao último registrado."""
        _conferir_intervalo(em, self.marcos[-1].em if self.marcos else None, None, agora)

    def conferir_correcao(self, evento: Evento, em: datetime, agora: datetime) -> datetime:
        """Confere o novo horário entre os eventos vizinhos e devolve o anterior."""
        posicoes = [i for i, marco in enumerate(self.marcos) if marco.evento == evento]
        if not posicoes:
            raise HorarioInvalido("Este evento ainda não foi registrado.")
        i = posicoes[-1]
        antes = self.marcos[i - 1].em if i > 0 else None
        depois = self.marcos[i + 1].em if i + 1 < len(self.marcos) else None
        _conferir_intervalo(em, antes, depois, agora)
        return self.marcos[i].em

    def tempos(self) -> Tempos:
        horas: dict[str, float] = {}
        for marco, seguinte in pairwise(self.marcos):
            duracao = (seguinte.em - marco.em) / timedelta(hours=1)
            etapa = _etapa(marco.evento, seguinte.evento)
            horas[etapa] = horas.get(etapa, 0.0) + duracao
        comeca_na_chegada = not self.marcos or self.marcos[0].evento == Evento.CHEGADA
        if not comeca_na_chegada:
            # Sobraria só o tempo fundeado entre um berço e outro, que não é a espera inteira
            horas.pop("espera_para_atracar_h", None)
        return Tempos(**horas, chegada_conhecida=comeca_na_chegada)


def _etapa(evento: Evento, seguinte: Evento) -> str:
    if evento in (Evento.ATRACACAO, Evento.MUDANCA_DE_BERCO) and seguinte == Evento.DESATRACACAO:
        return "atracado_sem_detalhe_h"
    return ETAPAS[evento] if seguinte in SEGUINTES[evento] else "estadia_sem_detalhe_h"


def _conferir_intervalo(
    em: datetime, antes: datetime | None, depois: datetime | None, agora: datetime
) -> None:
    if em > agora + TOLERANCIA:
        raise HorarioInvalido("O horário não pode estar no futuro.")
    if antes and em < antes:
        raise HorarioInvalido("O horário é anterior ao do evento que veio antes.")
    if depois and em > depois:
        raise HorarioInvalido("O horário é posterior ao do evento que veio depois.")


def _somar(*horas: float | None) -> float | None:
    conhecidas = [valor for valor in horas if valor is not None]
    return sum(conhecidas) if conhecidas else None
