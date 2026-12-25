"""Situação de um relatório pedido e os números do período que ele cobre."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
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


@dataclass(frozen=True, slots=True)
class Cobertura:
    """De que dias o sistema tem os dados completos de um porto."""

    acompanhado_desde: date | None = None  # primeira leitura das listas do porto
    historico_de: date | None = None
    historico_ate: date | None = None
    sem_chegada: int = 0  # navios do período que o porto publicou sem a data de chegada

    def falta_em(self, de: date, ate: date) -> bool:
        """Se algum dia do intervalo ficou sem acompanhamento. Sem nenhuma leitura, não se sabe."""
        if self.acompanhado_desde is None and self.historico_ate is None:
            return False
        # O primeiro dia descoberto só pode ser o do início ou o seguinte ao fim do histórico
        candidatos = [de]
        if self.historico_ate:
            candidatos.append(self.historico_ate + timedelta(days=1))
        return any(de <= dia <= ate and not self._cobre(dia) for dia in candidatos)

    def _cobre(self, dia: date) -> bool:
        if self.acompanhado_desde and dia >= self.acompanhado_desde:
            return True
        return bool(
            self.historico_de
            and self.historico_ate
            and self.historico_de <= dia <= self.historico_ate
        )


@dataclass(slots=True)
class Resumo:
    """Totais do período. O volume só conta depois que o navio sai com a operação encerrada."""

    navios: int = 0
    por_situacao: Counter[SituacaoDaEscala] = field(default_factory=Counter)
    sem_carga: int = 0  # navios cuja carga ninguém publicou
    sem_chegada: int = 0  # navios que contam no dia da atracação, sem a hora da chegada
    navios_por_carga: Counter[TipoCarga] = field(default_factory=Counter)
    volume_por_carga: defaultdict[TipoCarga, float] = field(
        default_factory=lambda: defaultdict(float)
    )
    saidas_por_carga: Counter[TipoCarga] = field(default_factory=Counter)
    chegadas: Counter[date] = field(default_factory=Counter)
    tem_estimativa: bool = False
    tem_historico: bool = False  # dados abertos, que pedem a citação da fonte
    # Cargas em que o volume somado tem alguma estimativa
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
        chegada: date | None = None,
    ) -> None:
        self.navios += 1
        self.por_situacao[situacao] += 1
        self._incluir_carga(carga, situacao == SituacaoDaEscala.CONCLUIDA, volume_estimado)
        self.tem_estimativa |= volume_estimado
        if chegada:
            self.chegadas[chegada] += 1
        self.espera_para_atracar_h.incluir(tempos.espera_para_atracar_h)
        # Antes da saída, estes tempos só têm as etapas que já terminaram e puxariam a média
        if situacao == SituacaoDaEscala.CONCLUIDA:
            self.atracado_h.incluir(tempos.atracado_h)
            self.estadia_h.incluir(tempos.estadia_h)

    def _incluir_carga(self, carga: Carga, saiu: bool, volume_estimado: bool) -> None:
        if carga.tipo is None or carga.volume is None:
            self.sem_carga += 1
            return
        self.navios_por_carga[carga.tipo] += 1
        if saiu:
            self.saidas_por_carga[carga.tipo] += 1
            self.volume_por_carga[carga.tipo] += carga.volume
            if volume_estimado:
                self.com_estimativa.add(carga.tipo)
