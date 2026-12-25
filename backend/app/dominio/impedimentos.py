"""Por que nenhum navio da fila pode atracar agora, e qual está mais perto disso."""

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum

from app.dominio.berco import Berco
from app.dominio.escala import Escala
from app.dominio.risco import CondicoesDoPorto, Fonte


class Impedimento(StrEnum):
    SEM_BERCO_COMPATIVEL = "SEM_BERCO_COMPATIVEL"  # nenhum berço do porto serve ao navio
    ANUENCIAS = "ANUENCIAS"
    CAPACIDADE = "CAPACIDADE"  # como o comprimento e o calado, é um dado que falta informar
    COMPRIMENTO = "COMPRIMENTO"
    CALADO = "CALADO"
    VENTO = "VENTO"
    MARE = "MARE"
    SEM_BERCO_LIVRE = "SEM_BERCO_LIVRE"  # os que servem ao navio estão ocupados ou em manutenção


@dataclass(frozen=True, slots=True)
class MaisPerto:
    escala: Escala
    faltas: tuple[Impedimento, ...]
    berco: Berco | None  # livre, e que já se sabe que serve ao navio


@dataclass(frozen=True, slots=True)
class SemSugestao:
    navios: dict[Impedimento, int]  # quantos da fila têm cada impedimento
    mais_perto: MaisPerto | None  # None se nenhum berço do porto serve a ninguém


def impedimentos(
    escala: Escala, bercos: Iterable[Berco], condicoes: CondicoesDoPorto
) -> tuple[Impedimento, ...]:
    """Tudo o que falta, e não só o primeiro motivo. Vazio se o navio pode atracar agora."""
    servem = [berco for berco in bercos if berco.pode_servir(escala)]
    bloqueios = {evento.fonte for evento in condicoes.bloqueios(escala)}
    situacao = {
        Impedimento.SEM_BERCO_COMPATIVEL: not servem,
        Impedimento.ANUENCIAS: bool(escala.anuencias_pendentes),
        Impedimento.CAPACIDADE: escala.navio.capacidade is None,
        Impedimento.COMPRIMENTO: escala.navio.comprimento_m is None,
        Impedimento.CALADO: escala.calado_m is None,
        Impedimento.VENTO: Fonte.CLIMA in bloqueios,
        Impedimento.MARE: Fonte.MARE in bloqueios,
        Impedimento.SEM_BERCO_LIVRE: bool(servem) and not any(b.disponivel for b in servem),
    }
    return tuple(impedimento for impedimento, existe in situacao.items() if existe)


def explicar(
    fila: Sequence[Escala], bercos: Sequence[Berco], condicoes: CondicoesDoPorto
) -> SemSugestao:
    """Recebe a fila já na ordem da política, que desempata quem está mais perto de atracar."""
    por_navio = [(escala, impedimentos(escala, bercos, condicoes)) for escala in fila]
    possiveis = [
        (escala, faltas)
        for escala, faltas in por_navio
        if Impedimento.SEM_BERCO_COMPATIVEL not in faltas
    ]
    mais_perto = None
    if possiveis:
        escala, faltas = min(possiveis, key=lambda item: len(item[1]))
        berco = next((berco for berco in bercos if berco.aceita(escala)), None)
        mais_perto = MaisPerto(escala, faltas, berco)
    contagem = Counter(falta for _, faltas in por_navio for falta in faltas)
    return SemSugestao(
        navios={i: contagem[i] for i in Impedimento if contagem[i]}, mais_perto=mais_perto
    )
