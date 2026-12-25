from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import datetime

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.database import Database

from app.banco import Documento
from app.dominio.escala import SituacaoDaEscala, TipoCarga

CAMPOS_CONFERIDOS = (
    "_id",
    "porto_id",
    "situacao",
    "navio",
    "carga",
    "calado_m",
    "tipo_de_atracacao",
    "anuencias",
    "chegada_prevista",
    "chegou_em",
    "na_fila_desde",
    "atracacao",
    "atracacoes_anteriores",
)


@dataclass(frozen=True, slots=True)
class FiltroDoHistorico:
    """Lista vazia não filtra. O período é o da chegada, sem incluir o instante final."""

    situacoes: Sequence[SituacaoDaEscala] = ()
    navios: Sequence[str] = ()
    cargas: Sequence[TipoCarga] = ()
    bercos: Sequence[ObjectId] = ()
    de: datetime | None = None
    ate: datetime | None = None


class RepositorioDeEscalas:
    """Cada mudança confere, no próprio filtro da escrita, se a escala ainda é a que foi lida.

    Assim, dois pedidos simultâneos nunca aplicam a mesma mudança: o segundo não encontra o
    documento e recebe None.
    """

    def __init__(self, banco: Database[Documento]) -> None:
        self._escalas = banco["escalas"]

    def por_id(self, porto_id: str, escala_id: ObjectId) -> Documento | None:
        return self._escalas.find_one({"_id": escala_id, "porto_id": porto_id})

    def listar(
        self, porto_id: str, situacao: SituacaoDaEscala, pular: int = 0, limite: int = 0
    ) -> list[Documento]:
        """Da chegada mais antiga para a mais nova. `limite` zero traz todas."""
        chegada = "chegada_prevista" if situacao == SituacaoDaEscala.ESPERADA else "chegou_em"
        return (
            self._escalas.find({"porto_id": porto_id, "situacao": situacao})
            .sort([(chegada, ASCENDING), ("_id", ASCENDING)])
            .skip(pular)
            .limit(limite)
            .to_list()
        )

    def atracadas_por_berco(self, porto_id: str) -> dict[ObjectId, Documento]:
        atracadas = self.listar(porto_id, SituacaoDaEscala.ATRACADA)
        return {escala["atracacao"]["berco_id"]: escala for escala in atracadas}

    def historico(
        self, porto_id: str, filtro: FiltroDoHistorico, pular: int, limite: int
    ) -> tuple[list[Documento], int]:
        """Uma página de quem já chegou, da chegada mais nova para a mais antiga, e o total."""
        consulta = _consulta_do_historico(porto_id, filtro)
        escalas = (
            self._escalas.find(consulta)
            .sort([("chegou_em", DESCENDING), ("_id", DESCENDING)])
            .skip(pular)
            .limit(limite)
            .to_list()
        )
        return escalas, self._escalas.count_documents(consulta)

    def chegadas(self, porto_id: str, de: datetime, ate: datetime) -> Iterator[Documento]:
        """Uma escala por vez, da chegada mais antiga à mais nova."""
        consulta = _consulta_do_historico(porto_id, FiltroDoHistorico(de=de, ate=ate))
        with self._escalas.find(consulta).sort(
            [("chegou_em", ASCENDING), ("_id", ASCENDING)]
        ) as cursor:
            yield from cursor

    def acompanhado_desde(self, porto_id: str) -> datetime | None:
        """A primeira vez em que as listas do porto foram lidas."""
        primeira = self._escalas.find_one(
            {"porto_id": porto_id, "importacao.visto_desde": {"$type": "date"}},
            {"importacao.visto_desde": 1},
            sort=[("importacao.visto_desde", ASCENDING)],
        )
        return primeira["importacao"]["visto_desde"] if primeira else None

    def contar_sem_chegada(self, porto_id: str, de: datetime, ate: datetime) -> int:
        """Navios que estiveram no porto no período, mas sem a data de chegada publicada."""
        no_periodo = {"$gte": de, "$lt": ate}
        return self._escalas.count_documents(
            {
                "porto_id": porto_id,
                "chegou_em": None,
                "situacao": {
                    "$nin": [SituacaoDaEscala.ESPERADA, SituacaoDaEscala.CANCELADA],
                },
                "$or": [
                    {"atracacao.inicio": no_periodo},
                    {"atracacao.inicio": None, "importacao.visto_desde": no_periodo},
                ],
            }
        )

    def navios_do_historico(self, porto_id: str) -> list[str]:
        consulta = _consulta_do_historico(porto_id, FiltroDoHistorico())
        return sorted(self._escalas.distinct("navio.nome", consulta), key=str.casefold)

    def usa_berco(self, porto_id: str, berco_id: ObjectId, *, so_atracadas: bool = False) -> bool:
        filtro: Documento = {"porto_id": porto_id}
        if so_atracadas:
            filtro |= {"situacao": SituacaoDaEscala.ATRACADA, "atracacao.berco_id": berco_id}
        else:
            filtro["$or"] = [
                {"atracacao.berco_id": berco_id},
                {"atracacoes_anteriores.berco_id": berco_id},
            ]
        return self._escalas.find_one(filtro, {"_id": 1}) is not None

    def renomear_berco(self, porto_id: str, berco_id: ObjectId, identificador: str) -> None:
        """Leva o nome novo às atracações, que guardam uma cópia dele."""
        self._escalas.update_many(
            {"porto_id": porto_id, "atracacao.berco_id": berco_id},
            {"$set": {"atracacao.berco_identificador": identificador}},
        )
        self._escalas.update_many(
            {"porto_id": porto_id, "atracacoes_anteriores.berco_id": berco_id},
            {"$set": {"atracacoes_anteriores.$[passagem].berco_identificador": identificador}},
            array_filters=[{"passagem.berco_id": berco_id}],
        )

    def ha_outro_navio(
        self,
        porto_id: str,
        berco_id: ObjectId,
        inicio: datetime,
        fim: datetime | None,
        exceto: ObjectId,
    ) -> bool:
        """Se outra escala ocupou o berço em parte do período. `fim` None vai até agora."""
        # `$not` com `$lte` também aceita `fim` nulo, de quem ainda está no berço
        periodo: Documento = {"berco_id": berco_id, "fim": {"$not": {"$lte": inicio}}}
        if fim:
            periodo["inicio"] = {"$lt": fim}
        atual = {f"atracacao.{campo}": condicao for campo, condicao in periodo.items()}
        filtro: Documento = {
            "porto_id": porto_id,  # sem ele, a consulta percorreria a coleção inteira
            "_id": {"$ne": exceto},
            # Quem saiu sem que o porto informasse a hora não prende o berço
            "$nor": [{"situacao": SituacaoDaEscala.CONCLUIDA, "atracacao.fim": None}],
            "$or": [atual, {"atracacoes_anteriores": {"$elemMatch": periodo}}],
        }
        return self._escalas.find_one(filtro, {"_id": 1}) is not None

    def das_viagens(
        self, porto_id: str, chaves: Sequence[str], imos: Sequence[str], desde: datetime
    ) -> list[Documento]:
        """As ativas, as que têm o número de uma das viagens e as recentes de um dos navios."""
        recente = [{"chegou_em": {"$gte": desde}}, {"chegada_prevista": {"$gte": desde}}]
        ativas = [SituacaoDaEscala.ESPERADA, SituacaoDaEscala.NA_FILA, SituacaoDaEscala.ATRACADA]
        return self._escalas.find(
            {
                "porto_id": porto_id,
                "$or": [
                    {"situacao": {"$in": ativas}},
                    {"importacao.chaves": {"$in": chaves}},
                    {"navio.imo": {"$in": imos}, "$or": recente},
                ],
            }
        ).to_list()

    def excluir(self, lida: Documento) -> None:
        """Exclui a escala se ela não mudou desde a leitura."""
        self._escalas.delete_one({campo: lida.get(campo) for campo in CAMPOS_CONFERIDOS})

    def inserir(self, escala: Documento) -> Documento:
        self._escalas.insert_one(escala)
        return escala

    def alterar(
        self,
        lida: Documento,
        campos: Documento,
        registros: Sequence[Documento] = (),
        remover: Sequence[str] = (),
    ) -> Documento | None:
        """Altera a escala se ela não mudou desde a leitura, e guarda os registros dos eventos.

        O índice único parcial lança `DuplicateKeyError` se o berço já estiver ocupado.
        """
        mudanca: Documento = {"$set": campos}
        if registros:
            mudanca["$push"] = {"registros": {"$each": list(registros)}}
        if remover:
            mudanca["$unset"] = dict.fromkeys(remover, "")
        return self._escalas.find_one_and_update(
            {campo: lida.get(campo) for campo in CAMPOS_CONFERIDOS},
            mudanca,
            return_document=ReturnDocument.AFTER,
        )


def _consulta_do_historico(porto_id: str, filtro: FiltroDoHistorico) -> Documento:
    chegada: Documento = {"$type": "date"}
    if filtro.de:
        chegada["$gte"] = filtro.de
    if filtro.ate:
        chegada["$lt"] = filtro.ate
    condicoes: list[Documento] = [{"chegou_em": chegada}]
    if not (filtro.de or filtro.ate):
        # Quem só foi anunciado, ou foi cancelado antes de chegar, não tem `chegou_em`. O navio que
        # o porto mostrou já atracado também pode não ter, mas esteve aqui
        condicoes = [
            {
                "$or": [
                    *condicoes,
                    {"situacao": SituacaoDaEscala.NA_FILA},
                    {"atracacao": {"$exists": True}},
                ]
            }
        ]
    consulta: Documento = {"porto_id": porto_id, "$and": condicoes}
    listas = {
        "situacao": filtro.situacoes,
        "navio.nome": filtro.navios,
        "carga.tipo": filtro.cargas,
    }
    consulta |= {campo: {"$in": list(valores)} for campo, valores in listas.items() if valores}
    if filtro.bercos:
        no_berco = {"$in": list(filtro.bercos)}
        condicoes.append(
            {
                "$or": [
                    {"atracacao.berco_id": no_berco},
                    {"atracacoes_anteriores.berco_id": no_berco},
                ]
            }
        )
    return consulta
