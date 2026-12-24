from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence
from enum import StrEnum
from typing import Any, ClassVar

from app.dominio.berco import Berco
from app.dominio.escala import Escala, TipoCarga
from app.dominio.risco import CondicoesDoPorto


class NomeDaPolitica(StrEnum):
    ORDEM_DE_CHEGADA = "ORDEM_DE_CHEGADA"
    PRIORIDADE_DE_CARGA = "PRIORIDADE_DE_CARGA"
    MARE = "MARE"


class PoliticaDeAtracacao(ABC):
    """Estratégia que decide a ordem da fila. Empates seguem a ordem de chegada."""

    nome: ClassVar[NomeDaPolitica]

    @abstractmethod
    def prioridade(self, escala: Escala, condicoes: CondicoesDoPorto) -> Any:
        """Chave de ordenação: o menor valor atraca primeiro."""

    def ordenar(self, fila: Iterable[Escala], condicoes: CondicoesDoPorto) -> list[Escala]:
        return sorted(fila, key=lambda e: (self.prioridade(e, condicoes), e.chegou_em))

    def sugerir(
        self, fila: Iterable[Escala], bercos: Sequence[Berco], condicoes: CondicoesDoPorto
    ) -> tuple[Escala, Berco] | None:
        """Primeiro navio da fila que pode atracar agora, com o primeiro berço que o aceita."""
        for escala in self.ordenar(fila, condicoes):
            if condicoes.bloqueios(escala):
                continue
            for berco in bercos:
                if berco.aceita(escala):
                    return escala, berco
        return None


class PorOrdemDeChegada(PoliticaDeAtracacao):
    nome = NomeDaPolitica.ORDEM_DE_CHEGADA

    def prioridade(self, escala: Escala, condicoes: CondicoesDoPorto) -> int:
        return 0


class PorPrioridadeDeCarga(PoliticaDeAtracacao):
    nome = NomeDaPolitica.PRIORIDADE_DE_CARGA

    ORDEM: ClassVar[dict[TipoCarga, int]] = {
        TipoCarga.GRANEL_LIQUIDO: 0,
        TipoCarga.GRANEL_SOLIDO: 1,
        TipoCarga.CONTEINERES: 2,
        TipoCarga.CARGA_GERAL: 3,
    }

    def prioridade(self, escala: Escala, condicoes: CondicoesDoPorto) -> int:
        return self.ORDEM[escala.carga.tipo]


class PorMare(PoliticaDeAtracacao):
    """Aproveita a maré atual: navios de maior calado primeiro, bloqueados por último."""

    nome = NomeDaPolitica.MARE

    def prioridade(self, escala: Escala, condicoes: CondicoesDoPorto) -> tuple[bool, float]:
        bloqueado = condicoes.mare is not None and condicoes.mare.bloqueia(escala)
        return bloqueado, -escala.calado_m


POLITICAS: dict[NomeDaPolitica, PoliticaDeAtracacao] = {
    politica.nome: politica for politica in (PorOrdemDeChegada(), PorPrioridadeDeCarga(), PorMare())
}
