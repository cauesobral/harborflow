"""Métricas lidas do banco no momento da coleta.

Valem em qualquer instância da API, também na Vercel, onde a memória não é compartilhada.
"""

import logging
from collections.abc import Iterator
from datetime import datetime, timedelta

from prometheus_client.core import GaugeMetricFamily, Metric
from pymongo.errors import PyMongoError

from app.dominio.escala import SituacaoDaEscala
from app.dominio.relatorio import SituacaoDoRelatorio
from app.dominio.situacao import Estado
from app.dominio.usuario import EventoDeAcesso
from app.repositorios.monitoramento import ATIVAS, RepositorioDeMonitoramento
from app.repositorios.portos import RepositorioDePortos
from app.servicos.situacao import ServicoDeSituacao

logger = logging.getLogger(__name__)

# Desligado e não verificado ficam de fora: não são bons nem ruins
VALOR_DO_ESTADO = {Estado.OPERANDO: 1.0, Estado.INSTAVEL: 0.5, Estado.FORA_DO_AR: 0.0}


class ColetorDoSistema:
    """O `prometheus_client` chama `collect` a cada coleta."""

    def __init__(
        self,
        situacao: ServicoDeSituacao,
        monitoramento: RepositorioDeMonitoramento,
        portos: RepositorioDePortos,
        agora: datetime,
    ) -> None:
        self._situacao = situacao
        self._monitoramento = monitoramento
        self._portos = portos
        self._agora = agora

    def collect(self) -> Iterator[Metric]:
        yield self._componentes()
        try:
            yield from self._do_banco()
        except PyMongoError as erro:
            logger.warning("Métricas do banco indisponíveis: %s", type(erro).__name__)

    def _componentes(self) -> Metric:
        medida = GaugeMetricFamily(
            "harborflow_componente_estado",
            "1 operando, 0.5 instável, 0 fora do ar",
            labels=["componente"],
        )
        for verificacao in self._situacao.obter(self._agora).componentes:
            if verificacao.estado in VALOR_DO_ESTADO:
                medida.add_metric([verificacao.componente], VALOR_DO_ESTADO[verificacao.estado])
        return medida

    def _do_banco(self) -> list[Metric]:
        """Combinações sem documentos saem com zero, para o gráfico não ter buracos."""
        portos = [porto["_id"] for porto in self._portos.listar()]

        contagem = self._monitoramento.escalas_ativas()
        escalas = GaugeMetricFamily(
            "harborflow_escalas",
            "Navios esperados, na fila e atracados",
            labels=["porto", "situacao"],
        )
        for porto in portos:
            for situacao in ATIVAS:
                escalas.add_metric([porto, situacao], contagem[porto, situacao])

        cadastrados = self._monitoramento.bercos()
        bercos = GaugeMetricFamily(
            "harborflow_bercos", "Berços por estado", labels=["porto", "estado"]
        )
        for porto in portos:
            ocupados = contagem[porto, SituacaoDaEscala.ATRACADA]
            bercos.add_metric([porto, "OCUPADO"], ocupados)
            bercos.add_metric([porto, "MANUTENCAO"], cadastrados[porto, True])
            bercos.add_metric([porto, "LIVRE"], max(cadastrados[porto, False] - ocupados, 0))

        importacoes = GaugeMetricFamily(
            "harborflow_importacao_timestamp_seconds",
            "Hora da última importação de navios anunciados",
            labels=["porto"],
        )
        for importacao in self._monitoramento.importacoes():
            if "atualizada_em" in importacao:
                hora = importacao["atualizada_em"].timestamp()
                importacoes.add_metric([importacao["_id"]], hora)

        por_situacao = self._monitoramento.relatorios()
        relatorios = GaugeMetricFamily(
            "harborflow_relatorios", "Relatórios dos últimos 7 dias", labels=["situacao"]
        )
        for situacao in SituacaoDoRelatorio:
            relatorios.add_metric([situacao], por_situacao[(situacao,)])

        por_evento = self._monitoramento.acessos(self._agora - timedelta(days=1))
        acessos = GaugeMetricFamily(
            "harborflow_acessos_24h", "Acessos das últimas 24 horas", labels=["evento"]
        )
        for evento in EventoDeAcesso:
            acessos.add_metric([evento], por_evento[(evento,)])
        return [escalas, bercos, importacoes, relatorios, acessos]
