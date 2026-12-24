import logging
from datetime import UTC, date, datetime, time, timedelta

from bson import Binary, ObjectId

from app.banco import Documento
from app.dominio.relatorio import SituacaoDoRelatorio
from app.integracoes.fila import FalhaNaFila, FilaDeRelatorios
from app.repositorios.escalas import RepositorioDeEscalas
from app.repositorios.relatorios import RepositorioDeRelatorios
from app.servicos.erros import Indisponivel, MuitasTentativas, NaoEncontrado
from app.servicos.planilha import FUSO, montar_planilha

logger = logging.getLogger(__name__)

PENDENTES_POR_USUARIO = 3
# Depois disso, a mensagem se perdeu: não impede novos pedidos
ESPERA_MAXIMA = timedelta(hours=1)
TENTATIVAS = 3
LISTADOS = 20
# Um documento do MongoDB vai até 16 MB
ARQUIVO_MAX = 15 * 1024 * 1024
# Uma função da Vercel tem tempo contado. O prazo é para começar um relatório, não para terminar
PRAZO_NA_API_S = 45


class ServicoDeRelatorios:
    """Quem pede só publica na fila; quem consome a fila chama `gerar`."""

    def __init__(
        self,
        relatorios: RepositorioDeRelatorios,
        escalas: RepositorioDeEscalas,
        fila: FilaDeRelatorios | None,
    ) -> None:
        self._relatorios = relatorios
        self._escalas = escalas
        self._fila = fila

    @property
    def disponivel(self) -> bool:
        return self._fila is not None

    def pedir(
        self, porto: Documento, de: date, ate: date, usuario_id: ObjectId, agora: datetime
    ) -> Documento:
        if self._fila is None:
            raise Indisponivel("Os relatórios não estão configurados.")
        pendentes = self._relatorios.contar_pendentes(usuario_id, agora - ESPERA_MAXIMA)
        if pendentes >= PENDENTES_POR_USUARIO:
            raise MuitasTentativas("Espere um dos seus relatórios ficar pronto.")
        relatorio = self._relatorios.inserir(
            {
                "usuario_id": usuario_id,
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
        try:
            self._fila.publicar(str(relatorio["_id"]))
        except FalhaNaFila as erro:
            logger.warning("RabbitMQ indisponível: %s", erro)
            self._relatorios.descartar(relatorio["_id"])
            raise Indisponivel("Não foi possível pedir o relatório. Tente mais tarde.") from erro
        return relatorio

    def listar(self, usuario_id: ObjectId) -> list[Documento]:
        return self._relatorios.do_usuario(usuario_id, LISTADOS)

    def marcar_vistos(self, usuario_id: ObjectId, ids: list[ObjectId]) -> None:
        self._relatorios.marcar_vistos(usuario_id, ids)

    def arquivo(self, usuario_id: ObjectId, relatorio_id: ObjectId) -> tuple[str, bytes]:
        relatorio = self._relatorios.pronto(usuario_id, relatorio_id)
        if relatorio is None:
            raise NaoEncontrado("Relatório não encontrado. Eles são apagados depois de 7 dias.")
        nome = f"navios-{relatorio['porto_id']}-{relatorio['de']}-a-{relatorio['ate']}.xlsx"
        return nome, bytes(relatorio["arquivo"])

    def processar(self) -> int:
        """Consome a fila dentro da API, onde não há um consumidor sempre ligado."""
        if self._fila is None:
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
        relatorio = ObjectId.is_valid(mensagem) and self._relatorios.iniciar(ObjectId(mensagem))
        if not relatorio:
            return True
        relatorio_id = relatorio["_id"]
        # Acima do limite só quando o processo caiu no meio, sem chegar a registrar a falha
        if relatorio["tentativas"] > TENTATIVAS:
            self._falhar(relatorio_id, "Não foi possível gerar o relatório.")
            return True
        try:
            arquivo, navios = self._montar(relatorio)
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

    def _montar(self, relatorio: Documento) -> tuple[bytes, int]:
        de, ate = (date.fromisoformat(relatorio[campo]) for campo in ("de", "ate"))
        inicio = datetime.combine(de, time.min, FUSO)
        fim = datetime.combine(ate + timedelta(days=1), time.min, FUSO)
        escalas = self._escalas.chegadas(relatorio["porto_id"], inicio, fim)
        return montar_planilha(relatorio["porto_nome"], de, ate, escalas, datetime.now(UTC))

    def _falhar(self, relatorio_id: ObjectId, motivo: str) -> None:
        self._relatorios.concluir(
            relatorio_id,
            {
                "situacao": SituacaoDoRelatorio.FALHOU,
                "concluido_em": datetime.now(UTC),
                "motivo_da_falha": motivo,
            },
        )
