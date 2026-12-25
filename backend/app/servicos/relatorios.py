import logging
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta

from bson import Binary, ObjectId

from app.banco import Documento
from app.dominio.relatorio import SituacaoDoRelatorio
from app.integracoes.fila import FalhaNaFila, FilaDeRelatorios
from app.mensagens import Tradutor
from app.repositorios.escalas import RepositorioDeEscalas
from app.repositorios.importacoes import RepositorioDeImportacoes
from app.repositorios.relatorios import RepositorioDeRelatorios, Solicitante
from app.servicos.cobertura import cobertura_do_porto
from app.servicos.erros import Indisponivel, MuitasTentativas, NaoEncontrado
from app.servicos.planilha import FUSO, montar_planilha

logger = logging.getLogger(__name__)

PENDENTES_POR_USUARIO = 3
# A demonstração é pública e não pode gastar a cota gratuita do banco e do RabbitMQ
PEDIDOS_POR_VISITA = 3
PEDIDOS_DE_VISITANTES = 30
JANELA_DOS_VISITANTES = timedelta(days=1)
# Depois disso, a mensagem se perdeu: não impede novos pedidos
ESPERA_MAXIMA = timedelta(hours=1)
TENTATIVAS = 3
LISTADOS = 20
# Um documento do MongoDB vai até 16 MB
ARQUIVO_MAX = 15 * 1024 * 1024
# Uma função da Vercel tem tempo contado. O prazo é para começar um relatório, não para terminar
PRAZO_NA_API_S = 45


def _mensagem(relatorio_id: ObjectId, idioma: str | None) -> str:
    """O código do pedido e o idioma em que a planilha vai sair. Sem idioma, é o português."""
    return f"{relatorio_id}:{idioma}" if idioma else str(relatorio_id)


class ServicoDeRelatorios:
    """Quem pede só publica na fila; quem consome a fila chama `gerar`."""

    def __init__(
        self,
        relatorios: RepositorioDeRelatorios,
        escalas: RepositorioDeEscalas,
        importacoes: RepositorioDeImportacoes,
        fila: FilaDeRelatorios | None,
    ) -> None:
        self._relatorios = relatorios
        self._escalas = escalas
        self._importacoes = importacoes
        self._fila = fila

    @property
    def disponivel(self) -> bool:
        return self._fila is not None

    def pedir(
        self,
        porto: Documento,
        de: date,
        ate: date,
        solicitante: Solicitante,
        agora: datetime,
        idioma: str | None = None,
    ) -> Documento:
        if self._fila is None:
            raise Indisponivel("Os relatórios não estão configurados.")
        relatorio = self._relatorios.inserir(
            {
                **solicitante.filtro,
                "porto_id": porto["_id"],
                "porto_nome": porto["nome"],
                "de": de.isoformat(),
                "ate": ate.isoformat(),
                "situacao": SituacaoDoRelatorio.NA_FILA,
                "pedido_em": agora,
                "tentativas": 0,
                "visto": False,
            }
        )
        # Conta depois de gravar: assim, pedidos simultâneos não passam do limite
        if excesso := self._excesso(solicitante, agora):
            self._relatorios.descartar(relatorio["_id"])
            raise excesso
        try:
            self._fila.publicar(_mensagem(relatorio["_id"], idioma))
        except FalhaNaFila as erro:
            logger.warning("RabbitMQ indisponível: %s", erro)
            self._relatorios.descartar(relatorio["_id"])
            raise Indisponivel("Não foi possível pedir o relatório. Tente mais tarde.") from erro
        return relatorio

    def _excesso(self, solicitante: Solicitante, agora: datetime) -> MuitasTentativas | None:
        """O erro para recusar o pedido que acabou de ser gravado, ou None."""
        if solicitante.visita:
            if self._relatorios.contar(solicitante) > PEDIDOS_POR_VISITA:
                return MuitasTentativas(
                    "Na demonstração, cada visita pode pedir {limite} relatórios.",
                    limite=PEDIDOS_POR_VISITA,
                )
            desde = agora - JANELA_DOS_VISITANTES
            if (
                self._relatorios.contar_da_conta(solicitante.usuario_id, desde)
                > PEDIDOS_DE_VISITANTES
            ):
                return MuitasTentativas(
                    "A demonstração chegou ao limite de relatórios por dia. Tente amanhã."
                )
        elif self._pendentes(solicitante, agora) > PENDENTES_POR_USUARIO:
            return MuitasTentativas("Espere um dos seus relatórios ficar pronto.")
        return None

    def _pendentes(self, solicitante: Solicitante, agora: datetime) -> int:
        return self._relatorios.contar_pendentes(solicitante, agora - ESPERA_MAXIMA)

    def listar(self, solicitante: Solicitante) -> list[Documento]:
        return self._relatorios.listar(solicitante, LISTADOS)

    def marcar_vistos(self, solicitante: Solicitante, ids: list[ObjectId]) -> None:
        self._relatorios.marcar_vistos(solicitante, ids)

    def arquivo(self, solicitante: Solicitante, relatorio_id: ObjectId) -> tuple[str, bytes]:
        relatorio = self._relatorios.pronto(solicitante, relatorio_id)
        if relatorio is None:
            raise NaoEncontrado("Relatório não encontrado. Eles são apagados depois de 7 dias.")
        nome = f"navios-{relatorio['porto_id']}-{relatorio['de']}-a-{relatorio['ate']}.xlsx"
        return nome, bytes(relatorio["arquivo"])

    def processar(self, solicitante: Solicitante, agora: datetime) -> int:
        """Consome a fila dentro da API, onde não há um consumidor sempre ligado.

        Só para quem espera um relatório: a demonstração é pública, e cada chamada abre uma das
        poucas conexões do RabbitMQ gratuito.
        """
        if self._fila is None or not self._pendentes(solicitante, agora):
            return 0
        try:
            return self._fila.esvaziar(self.gerar, PRAZO_NA_API_S)
        except FalhaNaFila as erro:
            logger.warning("RabbitMQ indisponível: %s", erro)
            raise Indisponivel("A fila de relatórios não respondeu.") from erro

    def gerar(self, mensagem: str) -> bool:
        """Gera a planilha de um pedido. False devolve a mensagem à fila, para tentar de novo.

        O RabbitMQ pode entregar a mesma mensagem mais de uma vez; um relatório que já terminou
        é ignorado.
        """
        codigo, _, idioma = mensagem.partition(":")
        relatorio = ObjectId.is_valid(codigo) and self._relatorios.iniciar(ObjectId(codigo))
        if not relatorio:
            return True
        relatorio_id = relatorio["_id"]
        # Acima do limite só quando o processo caiu no meio, sem chegar a registrar a falha
        if relatorio["tentativas"] > TENTATIVAS:
            self._falhar(relatorio_id, "Não foi possível gerar o relatório.")
            return True
        try:
            arquivo, navios = self._montar(relatorio, idioma or None)
        except Exception:
            logger.exception("Falha ao gerar o relatório %s", relatorio_id)
            if relatorio["tentativas"] < TENTATIVAS:
                return False
            self._falhar(relatorio_id, "Não foi possível gerar o relatório.")
            return True
        if len(arquivo) > ARQUIVO_MAX:
            self._falhar(relatorio_id, "O período tem navios demais. Peça um período menor.")
            return True
        self._relatorios.concluir(
            relatorio_id,
            {
                "situacao": SituacaoDoRelatorio.PRONTO,
                "concluido_em": datetime.now(UTC),
                "navios": navios,
                "arquivo": Binary(arquivo),
            },
        )
        return True

    def _montar(self, relatorio: Documento, idioma: str | None) -> tuple[bytes, int]:
        de, ate = (date.fromisoformat(relatorio[campo]) for campo in ("de", "ate"))
        inicio = datetime.combine(de, time.min, FUSO)
        fim = datetime.combine(ate + timedelta(days=1), time.min, FUSO)
        porto_id = relatorio["porto_id"]
        cobertura = replace(
            cobertura_do_porto(porto_id, self._escalas, self._importacoes),
            sem_chegada=self._escalas.contar_sem_chegada(porto_id, inicio, fim),
        )
        return montar_planilha(
            relatorio["porto_nome"],
            de,
            ate,
            self._escalas.chegadas(porto_id, inicio, fim),
            datetime.now(UTC),
            cobertura,
            Tradutor(idioma),
        )

    def _falhar(self, relatorio_id: ObjectId, motivo: str) -> None:
        self._relatorios.concluir(
            relatorio_id,
            {
                "situacao": SituacaoDoRelatorio.FALHOU,
                "concluido_em": datetime.now(UTC),
                "motivo_da_falha": motivo,
            },
        )
