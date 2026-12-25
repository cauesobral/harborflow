"""Plano de berços: a previsão de quem ocupa cada berço e quando."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum

from app.dominio.berco import Berco
from app.dominio.escala import Escala

# Um navio desatraca, o canal fica livre e o seguinte faz a manobra de atracação
INTERVALO_ENTRE_NAVIOS = timedelta(hours=2)


class MotivoSemBerco(StrEnum):
    FORA_DE_USO = "FORA_DE_USO"  # caberia em um que está em manutenção ou ocupado sem previsão
    CARGA = "CARGA"
    COMPRIMENTO = "COMPRIMENTO"
    CALADO = "CALADO"
    COMPRIMENTO_NAO_INFORMADO = "COMPRIMENTO_NAO_INFORMADO"
    CALADO_NAO_INFORMADO = "CALADO_NAO_INFORMADO"


@dataclass(frozen=True, slots=True)
class SemBerco:
    escala: Escala
    motivo: MotivoSemBerco


@dataclass(frozen=True, slots=True)
class Ocupacao:
    escala: Escala
    berco: Berco
    inicio: datetime
    fim: datetime
    # Falso em quem já está atracado sem que o porto tenha informado desde quando
    inicio_conhecido: bool = True


@dataclass(slots=True)
class Plano:
    ocupacoes: list[Ocupacao] = field(default_factory=list)
    sem_berco: list[SemBerco] = field(default_factory=list)


def planejar(
    navios: Iterable[Escala],
    bercos: Sequence[Berco],
    livre_em: Mapping[str, datetime],
    agora: datetime,
) -> Plano:
    """Dá a cada navio, na ordem recebida, o berço que o atende mais cedo.

    `livre_em` traz a saída prevista de quem está atracado, pelo id do berço. O navio que ainda
    vai chegar ocupa o berço a partir da chegada. O plano não prevê vento, chuva nem maré. Berços
    em manutenção ou ocupados por um navio sem carga, que não tem saída prevista, ficam de fora.
    """
    disponivel = _disponibilidade(bercos, livre_em, agora)
    plano = Plano()
    for escala in navios:
        possiveis = [b for b in bercos if b.disponivel and b.comporta(escala)]
        if not possiveis:
            plano.sem_berco.append(SemBerco(escala, _motivo(escala, bercos)))
            continue
        berco = min(possiveis, key=lambda b: disponivel[b.id])
        inicio = max(disponivel[berco.id], escala.chegou_em)
        fim = inicio + timedelta(hours=escala.tempo_estimado_h)
        plano.ocupacoes.append(Ocupacao(escala, berco, inicio, fim))
        disponivel[berco.id] = fim + INTERVALO_ENTRE_NAVIOS
    return plano


def _motivo(escala: Escala, bercos: Sequence[Berco]) -> MotivoSemBerco:
    """O primeiro limite em que o navio para: a carga, depois o comprimento e o calado."""
    if any(berco.comporta(escala) for berco in bercos):
        return MotivoSemBerco.FORA_DE_USO
    if not any(escala.carga.tipo in berco.tipos_carga for berco in bercos):
        return MotivoSemBerco.CARGA
    if not any(berco.serve_para(escala) for berco in bercos):
        if escala.navio.comprimento_m is None:
            return MotivoSemBerco.COMPRIMENTO_NAO_INFORMADO
        return MotivoSemBerco.COMPRIMENTO
    if escala.calado_m is None:
        return MotivoSemBerco.CALADO_NAO_INFORMADO
    return MotivoSemBerco.CALADO


def programar(
    ordem: Mapping[str, Sequence[Escala]],
    bercos: Sequence[Berco],
    livre_em: Mapping[str, datetime],
    agora: datetime,
    pronto_em: Mapping[str, datetime],
) -> list[Ocupacao]:
    """Calcula os horários de uma ordem já decidida, dada pelo id de cada berço.

    `pronto_em` traz, pelo id da escala, quem só pode atracar algum tempo depois de chegar.
    """
    disponivel = _disponibilidade(bercos, livre_em, agora)
    ocupacoes = []
    for berco in bercos:
        for escala in ordem.get(berco.id, ()):
            inicio = max(disponivel[berco.id], pronto_em.get(escala.id, escala.chegou_em))
            fim = inicio + timedelta(hours=escala.tempo_estimado_h)
            ocupacoes.append(Ocupacao(escala, berco, inicio, fim))
            disponivel[berco.id] = fim + INTERVALO_ENTRE_NAVIOS
    return ocupacoes


def _disponibilidade(
    bercos: Sequence[Berco], livre_em: Mapping[str, datetime], agora: datetime
) -> dict[str, datetime]:
    return {
        berco.id: max(livre_em[berco.id] + INTERVALO_ENTRE_NAVIOS, agora)
        if berco.id in livre_em
        else agora
        for berco in bercos
    }
