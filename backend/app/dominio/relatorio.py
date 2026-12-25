"""Situação de um relatório pedido e os números do período que ele cobre."""

from collections import Counter
from dataclasses import dataclass, field
from enum import StrEnum

from app.dominio.escala import Carga, SituacaoDaEscala, TipoCarga
from app.dominio.movimentacao import Tempos


class SituacaoDoRelatorio(StrEnum):
    NA_FILA = "NA_FILA"
    PROCESSANDO = "PROCESSANDO"
    PRONTO = "PRONTO"
    FALHOU = "FALHOU"


PENDENTES = (SituacaoDoRelatorio.NA_FILA, SituacaoDoRelatorio.PROCESSANDO)


@dataclass(slots=True)
class Media:
    """Média calculada aos poucos, sem guardar os valores."""

    soma: float = 0
    quantidade: int = 0

    def incluir(self, valor: float | None) -> None:
        if valor is not None:
            self.soma += valor
            self.quantidade += 1

    @property
    def valor(self) -> float | None:
        return self.soma / self.quantidade if self.quantidade else None


@dataclass(slots=True)
class Resumo:
    """Totais do período. O volume só conta depois que o navio sai com a operação encerrada."""

    navios: int = 0
    por_situacao: Counter[SituacaoDaEscala] = field(default_factory=Counter)
    navios_por_carga: Counter[TipoCarga] = field(default_factory=Counter)
    volume_por_carga: Counter[TipoCarga] = field(default_factory=Counter)
    com_estimativa: set[TipoCarga] = field(default_factory=set)
    espera_para_atracar_h: Media = field(default_factory=Media)
    atracado_h: Media = field(default_factory=Media)
    estadia_h: Media = field(default_factory=Media)

    def incluir(
        self,
        situacao: SituacaoDaEscala,
        carga: Carga,
        tempos: Tempos,
        volume_estimado: bool = False,
    ) -> None:
        self.navios += 1
        self.por_situacao[situacao] += 1
        self.navios_por_carga[carga.tipo] += 1
        if situacao == SituacaoDaEscala.CONCLUIDA:
            self.volume_por_carga[carga.tipo] += carga.volume
            if volume_estimado:
                self.com_estimativa.add(carga.tipo)
        self.espera_para_atracar_h.incluir(tempos.espera_para_atracar_h)
        self.atracado_h.incluir(tempos.atracado_h)
        self.estadia_h.incluir(tempos.estadia_h)
