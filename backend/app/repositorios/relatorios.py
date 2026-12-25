from dataclasses import dataclass
from datetime import datetime

from bson import ObjectId
from pymongo import DESCENDING, ReturnDocument
from pymongo.database import Database

from app.banco import Documento
from app.dominio.relatorio import PENDENTES, SituacaoDoRelatorio

SEM_ARQUIVO = {"arquivo": 0}


@dataclass(frozen=True, slots=True)
class Solicitante:
    """Dono de um relatório. Os visitantes usam a mesma conta, e a visita separa cada um."""

    usuario_id: ObjectId
    visita: ObjectId | None = None

    @property
    def filtro(self) -> Documento:
        # Procurar None também encontra os documentos sem o campo
        return {"usuario_id": self.usuario_id, "visita": self.visita}


class RepositorioDeRelatorios:
    """Pedidos de relatório, com a planilha pronta. O banco os apaga depois de 7 dias."""

    def __init__(self, banco: Database[Documento]) -> None:
        self._relatorios = banco["relatorios"]

    def inserir(self, relatorio: Documento) -> Documento:
        self._relatorios.insert_one(relatorio)
        return relatorio

    def descartar(self, relatorio_id: ObjectId) -> None:
        self._relatorios.delete_one({"_id": relatorio_id})

    def descartar_do_usuario(self, usuario_id: ObjectId) -> None:
        self._relatorios.delete_many({"usuario_id": usuario_id})

    def listar(self, solicitante: Solicitante, limite: int) -> list[Documento]:
        return (
            self._relatorios.find(solicitante.filtro, SEM_ARQUIVO)
            .sort([("pedido_em", DESCENDING), ("_id", DESCENDING)])
            .limit(limite)
            .to_list()
        )

    def contar_da_conta(self, usuario_id: ObjectId, desde: datetime) -> int:
        """Todos os pedidos da conta: para o visitante, os de todas as visitas."""
        return self._relatorios.count_documents(
            {"usuario_id": usuario_id, "pedido_em": {"$gte": desde}}
        )

    def contar(self, solicitante: Solicitante) -> int:
        return self._relatorios.count_documents(solicitante.filtro)

    def contar_pendentes(self, solicitante: Solicitante, desde: datetime) -> int:
        return self._relatorios.count_documents(
            {
                **solicitante.filtro,
                "situacao": {"$in": list(PENDENTES)},
                "pedido_em": {"$gte": desde},
            }
        )

    def pronto(self, solicitante: Solicitante, relatorio_id: ObjectId) -> Documento | None:
        """O relatório com a planilha."""
        return self._relatorios.find_one(
            {
                "_id": relatorio_id,
                **solicitante.filtro,
                "situacao": SituacaoDoRelatorio.PRONTO,
            }
        )

    def iniciar(self, relatorio_id: ObjectId) -> Documento | None:
        """Conta mais uma tentativa. None se o relatório já terminou ou foi apagado."""
        return self._relatorios.find_one_and_update(
            {"_id": relatorio_id, "situacao": {"$in": list(PENDENTES)}},
            {"$set": {"situacao": SituacaoDoRelatorio.PROCESSANDO}, "$inc": {"tentativas": 1}},
            return_document=ReturnDocument.AFTER,
        )

    def concluir(self, relatorio_id: ObjectId, campos: Documento) -> None:
        self._relatorios.update_one(
            {"_id": relatorio_id, "situacao": SituacaoDoRelatorio.PROCESSANDO}, {"$set": campos}
        )

    def marcar_vistos(self, solicitante: Solicitante, ids: list[ObjectId]) -> None:
        self._relatorios.update_many(
            {"_id": {"$in": ids}, **solicitante.filtro, "situacao": {"$nin": list(PENDENTES)}},
            {"$set": {"visto": True}},
        )
