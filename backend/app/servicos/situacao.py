import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from threading import Lock

from pymongo.errors import PyMongoError

from app.dominio.situacao import Componente, Estado, estado_geral
from app.integracoes.fila import FalhaNaFila, FilaDeRelatorios
from app.integracoes.listas_de_navios import ListaDeNavios
from app.repositorios.monitoramento import RepositorioDeMonitoramento
from app.repositorios.portos import RepositorioDePortos
from app.servicos.previsao import VALIDADE, ServicoDePrevisao

logger = logging.getLogger(__name__)

# A página de status é pública: sem isto, cada visita abriria uma conexão com o RabbitMQ
INTERVALO = timedelta(seconds=55)


@dataclass(frozen=True, slots=True)
class Verificacao:
    componente: Componente
    estado: Estado
    atualizado_em: datetime | None = None
    """De quando são os dados, nos componentes que buscam dados fora."""


@dataclass(frozen=True, slots=True)
class Situacao:
    estado: Estado
    verificada_em: datetime
    componentes: list[Verificacao]


class ServicoDeSituacao:
    """Confere as partes do sistema, no máximo uma vez por minuto.

    Há uma instância por processo, porque ela guarda a última verificação.
    """

    def __init__(
        self,
        monitoramento: RepositorioDeMonitoramento,
        portos: RepositorioDePortos,
        previsoes: ServicoDePrevisao,
        fila: FilaDeRelatorios | None,
        listas: Mapping[str, ListaDeNavios],
    ) -> None:
        self._monitoramento = monitoramento
        self._portos = portos
        self._previsoes = previsoes
        self._fila = fila
        self._listas = listas
        self._trava = Lock()
        self._ultima: Situacao | None = None

    def obter(self, agora: datetime) -> Situacao:
        with self._trava:
            if self._ultima is None or agora - self._ultima.verificada_em >= INTERVALO:
                self._ultima = self._verificar(agora)
            return self._ultima

    def _verificar(self, agora: datetime) -> Situacao:
        try:
            self._monitoramento.conferir()
            componentes = [
                Verificacao(Componente.BANCO, Estado.OPERANDO),
                self._previsao(agora),
                self._navios_anunciados(),
            ]
        except PyMongoError as erro:
            logger.warning("MongoDB indisponível: %s", type(erro).__name__)
            # A previsão e os navios são lidos do banco: sem ele, não há como saber
            componentes = [
                Verificacao(Componente.BANCO, Estado.FORA_DO_AR),
                Verificacao(Componente.PREVISAO, Estado.NAO_VERIFICADO),
                Verificacao(Componente.NAVIOS_ANUNCIADOS, Estado.NAO_VERIFICADO),
            ]
        componentes.append(self._relatorios())
        geral = estado_geral({v.componente: v.estado for v in componentes})
        return Situacao(geral, agora, componentes)

    def _previsao(self, agora: datetime) -> Verificacao:
        """Um porto basta: todos usam a mesma Open-Meteo, que limita as consultas."""
        portos = self._portos.listar()
        if not portos:
            return Verificacao(Componente.PREVISAO, Estado.NAO_VERIFICADO)
        obtidas = [p["obtido_em"] for p in self._previsoes.obter(portos[0], agora) if p]
        if not obtidas:
            return Verificacao(Componente.PREVISAO, Estado.FORA_DO_AR)
        em_dia = len(obtidas) == 2 and agora - min(obtidas) < VALIDADE
        estado = Estado.OPERANDO if em_dia else Estado.INSTAVEL
        return Verificacao(Componente.PREVISAO, estado, min(obtidas))

    def _navios_anunciados(self) -> Verificacao:
        """Olha a última importação, sem fazer outra: quem importa é o site, ao ser aberto."""
        if not self._listas:
            return Verificacao(Componente.NAVIOS_ANUNCIADOS, Estado.DESLIGADO)
        importacoes = [i for i in self._monitoramento.importacoes() if i["_id"] in self._listas]
        datas = [i["atualizada_em"] for i in importacoes if "atualizada_em" in i]
        if any("falhou_em" in i for i in importacoes):
            estado = Estado.INSTAVEL
        else:
            estado = Estado.OPERANDO if datas else Estado.NAO_VERIFICADO
        return Verificacao(Componente.NAVIOS_ANUNCIADOS, estado, min(datas, default=None))

    def _relatorios(self) -> Verificacao:
        if self._fila is None:
            return Verificacao(Componente.RELATORIOS, Estado.DESLIGADO)
        try:
            self._fila.conferir()
        except FalhaNaFila as erro:
            logger.warning("RabbitMQ indisponível: %s", erro)
            return Verificacao(Componente.RELATORIOS, Estado.FORA_DO_AR)
        return Verificacao(Componente.RELATORIOS, Estado.OPERANDO)
