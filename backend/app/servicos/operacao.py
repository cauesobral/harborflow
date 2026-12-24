from collections.abc import Mapping
from datetime import datetime
from typing import Any

from bson import ObjectId
from pymongo.errors import DuplicateKeyError

from app.banco import Documento
from app.dominio.berco import Berco
from app.dominio.escala import SituacaoDaEscala
from app.dominio.politicas import POLITICAS, NomeDaPolitica
from app.dominio.risco import CondicoesDoPorto, Fonte
from app.repositorios.bercos import RepositorioDeBercos
from app.repositorios.escalas import RepositorioDeEscalas
from app.servicos.conversao import para_berco, para_condicoes, para_escala
from app.servicos.erros import Conflito, DadosInvalidos, NaoEncontrado
from app.servicos.previsao import ServicoDePrevisao

MOTIVOS = {Fonte.CLIMA: "clima", Fonte.MARE: "maré"}


class ServicoDeOperacao:
    """Fila, atracações e painel de um porto."""

    def __init__(
        self,
        escalas: RepositorioDeEscalas,
        bercos: RepositorioDeBercos,
        previsoes: ServicoDePrevisao,
    ) -> None:
        self._escalas = escalas
        self._bercos = bercos
        self._previsoes = previsoes

    def listar(
        self, porto_id: str, situacao: SituacaoDaEscala, pular: int, limite: int
    ) -> list[Documento]:
        return self._escalas.listar(porto_id, situacao, pular, limite)

    def historico(self, porto_id: str, pular: int, limite: int) -> list[Documento]:
        return self._escalas.historico(porto_id, pular, limite)

    def incluir_na_fila(self, porto_id: str, dados: Documento, agora: datetime) -> Documento:
        return self._escalas.inserir(
            {
                "porto_id": porto_id,
                **dados,
                "chegou_em": agora,
                "situacao": SituacaoDaEscala.NA_FILA,
            }
        )

    def alterar_na_fila(self, porto_id: str, escala_id: ObjectId, campos: Documento) -> Documento:
        """Altera ou cancela uma escala que ainda não atracou."""
        if not campos:
            return self._buscar(porto_id, escala_id)
        alterada = self._escalas.alterar_na_fila(porto_id, escala_id, campos)
        if alterada is None:
            self._buscar(porto_id, escala_id)
            raise Conflito("O navio não está mais na fila.")
        return alterada

    def atracar(
        self,
        porto: Documento,
        escala_id: ObjectId,
        berco_id: ObjectId,
        politica: NomeDaPolitica | None,
        operador_id: ObjectId,
        agora: datetime,
    ) -> Documento:
        porto_id = porto["_id"]
        documento = self._buscar(porto_id, escala_id)
        if documento["situacao"] != SituacaoDaEscala.NA_FILA:
            raise Conflito("O navio não está mais na fila.")
        berco = self._bercos.por_id(porto_id, berco_id)
        if berco is None:
            raise NaoEncontrado("Berço não encontrado.")
        if berco["em_manutencao"]:
            raise Conflito("O berço está em manutenção.")
        escala = para_escala(documento)
        if not para_berco(berco).aceita(escala):
            raise DadosInvalidos("O berço não aceita o tipo de carga ou o comprimento do navio.")
        if bloqueios := self._condicoes(porto, agora).bloqueios(escala):
            motivos = " e ".join(MOTIVOS[evento.fonte] for evento in bloqueios)
            raise Conflito(f"As condições do porto impedem esta atracação agora: {motivos}.")

        atracacao = {
            "berco_id": berco_id,
            "berco_identificador": berco["identificador"],
            "inicio": agora,
            "fim": None,
            "operador_id": operador_id,
            "politica": politica,
        }
        try:
            atracada = self._escalas.atracar(documento, atracacao)
        except DuplicateKeyError as erro:
            raise Conflito("O berço já está ocupado.") from erro
        if atracada is None:
            raise Conflito("O navio mudou enquanto era atracado. Atualize a fila.")
        return atracada

    def liberar(self, porto_id: str, escala_id: ObjectId, agora: datetime) -> Documento:
        liberada = self._escalas.liberar(porto_id, escala_id, agora)
        if liberada is None:
            self._buscar(porto_id, escala_id)
            raise Conflito("O navio não está atracado.")
        return liberada

    def avancar_turno(self, porto_id: str, agora: datetime) -> int:
        """Libera todos os berços ocupados e devolve quantos foram."""
        return self._escalas.liberar_todas(porto_id, agora)

    def fila(self, porto: Documento, politica: NomeDaPolitica, agora: datetime) -> list[Documento]:
        """Fila na ordem da política, com o risco e o tempo estimado de cada navio."""
        porto_id = porto["_id"]
        fila = self._escalas.listar(porto_id, SituacaoDaEscala.NA_FILA)
        atracadas = self._escalas.atracadas_por_berco(porto_id)
        bercos = _para_bercos(self._bercos.listar(porto_id), atracadas)
        return _ordenar(fila, politica, self._condicoes(porto, agora), bercos)

    def painel(self, porto: Documento, agora: datetime) -> dict[str, Any]:
        porto_id = porto["_id"]
        politica = NomeDaPolitica(porto["politica_padrao"])
        fila = self._escalas.listar(porto_id, SituacaoDaEscala.NA_FILA)
        atracadas = self._escalas.atracadas_por_berco(porto_id)
        bercos = self._bercos.listar(porto_id)
        bercos_do_dominio = _para_bercos(bercos, atracadas)
        clima, mare = self._previsoes.obter(porto, agora)
        condicoes = para_condicoes(porto, clima, mare)
        sugestao = POLITICAS[politica].sugerir(
            [para_escala(escala) for escala in fila],
            bercos_do_dominio,
            condicoes,
        )
        return {
            "porto": porto,
            "clima": condicoes.clima
            and {
                "vento_ms": condicoes.clima.vento_ms,
                "chuva_mm": condicoes.clima.chuva_mm,
                "nivel": condicoes.clima.nivel.name,
                "obtido_em": clima["obtido_em"],
            },
            "mare": condicoes.mare
            and {
                "altura_m": condicoes.mare.altura_m,
                "profundidade_disponivel_m": condicoes.mare.profundidade_disponivel_m,
                "calado_maximo_m": condicoes.mare.calado_maximo_m,
                "nivel": condicoes.mare.nivel.name,
                "obtido_em": mare["obtido_em"],
            },
            "fila": _ordenar(fila, politica, condicoes, bercos_do_dominio),
            "bercos": [{**berco, "escala": atracadas.get(berco["_id"])} for berco in bercos],
            "sugestao": sugestao
            and {
                "escala_id": sugestao[0].id,
                "navio": sugestao[0].navio.nome,
                "berco_id": sugestao[1].id,
                "berco": sugestao[1].identificador,
                "politica": politica,
            },
        }

    def _condicoes(self, porto: Documento, agora: datetime) -> CondicoesDoPorto:
        return para_condicoes(porto, *self._previsoes.obter(porto, agora))

    def _buscar(self, porto_id: str, escala_id: ObjectId) -> Documento:
        escala = self._escalas.por_id(porto_id, escala_id)
        if escala is None:
            raise NaoEncontrado("Escala não encontrada.")
        return escala


def _para_bercos(bercos: list[Documento], atracadas: Mapping[ObjectId, Documento]) -> list[Berco]:
    return [para_berco(berco, ocupado=berco["_id"] in atracadas) for berco in bercos]


def _ordenar(
    fila: list[Documento],
    politica: NomeDaPolitica,
    condicoes: CondicoesDoPorto,
    bercos: list[Berco],
) -> list[Documento]:
    documentos = {str(escala["_id"]): escala for escala in fila}
    return [
        {
            **documentos[escala.id],
            "risco": condicoes.status(escala),
            "bloqueios": [evento.fonte for evento in condicoes.bloqueios(escala)],
            "cabe_no_porto": any(berco.comporta(escala) for berco in bercos),
            "bercos_livres": [berco.id for berco in bercos if berco.aceita(escala)],
            "tempo_estimado_h": escala.tempo_estimado_h,
        }
        for escala in POLITICAS[politica].ordenar(map(para_escala, fila), condicoes)
    ]
