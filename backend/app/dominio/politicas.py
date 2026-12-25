from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence
from enum import StrEnum
from typing import ClassVar

from app.dominio.berco import Berco
from app.dominio.escala import Escala, TipoDeAtracacao
from app.dominio.risco import CondicoesDoPorto


class NomeDaPolitica(StrEnum):
    TIPO_DE_ATRACACAO = "TIPO_DE_ATRACACAO"
    ORDEM_DE_CHEGADA = "ORDEM_DE_CHEGADA"

    @classmethod
    def _missing_(cls, value: object) -> "NomeDaPolitica | None":
        """Lê os nomes antigos enquanto `scripts.importar_json` não atualiza o banco."""
        return {
            "PRIORIDADE_DE_CARGA": cls.TIPO_DE_ATRACACAO,
            "MARE": cls.ORDEM_DE_CHEGADA,
        }.get(str(value))


class PoliticaDeAtracacao(ABC):
    """Estratégia que decide a ordem da fila. Empates seguem a ordem de chegada.

    Quem perdeu a vez conta a partir desse momento.
    """

    nome: ClassVar[NomeDaPolitica]

    @abstractmethod
    def prioridade(self, escala: Escala) -> int:
        """Chave de ordenação: o menor valor atraca primeiro."""

    def ordenar(self, fila: Iterable[Escala]) -> list[Escala]:
        return sorted(fila, key=lambda e: (self.prioridade(e), e.posicao_na_fila))

    def sugerir(
        self, fila: Iterable[Escala], bercos: Sequence[Berco], condicoes: CondicoesDoPorto
    ) -> tuple[Escala, Berco] | None:
        """Primeiro navio da fila que pode atracar agora, com o primeiro berço que o aceita."""
        for escala in self.ordenar(fila):
            if not pode_atracar(escala, condicoes):
                continue
            for berco in bercos:
                if berco.aceita(escala):
                    return escala, berco
        return None

    def preteridos(
        self, escala: Escala, berco: Berco, fila: Iterable[Escala], condicoes: CondicoesDoPorto
    ) -> list[Escala]:
        """Navios à frente deste que também poderiam atracar agora no berço.

        Passar à frente deles é permitido, mas exige um motivo. Quem não pode atracar perde a
        vez sem travar os de trás.
        """
        a_frente = []
        for outra in self.ordenar(fila):
            if outra.id == escala.id:
                break
            if berco.aceita(outra) and pode_atracar(outra, condicoes):
                a_frente.append(outra)
        return a_frente


def pode_atracar(escala: Escala, condicoes: CondicoesDoPorto) -> bool:
    return not (escala.a_completar or escala.anuencias_pendentes or condicoes.bloqueios(escala))


class PorTipoDeAtracacao(PoliticaDeAtracacao):
    nome = NomeDaPolitica.TIPO_DE_ATRACACAO

    def prioridade(self, escala: Escala) -> int:
        return list(TipoDeAtracacao).index(escala.tipo_de_atracacao)


class PorOrdemDeChegada(PoliticaDeAtracacao):
    nome = NomeDaPolitica.ORDEM_DE_CHEGADA

    def prioridade(self, escala: Escala) -> int:
        return 0


POLITICAS: dict[NomeDaPolitica, PoliticaDeAtracacao] = {
    politica.nome: politica for politica in (PorTipoDeAtracacao(), PorOrdemDeChegada())
}
