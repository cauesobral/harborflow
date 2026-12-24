from datetime import datetime
from typing import Any

from bson import ObjectId
from pymongo.errors import DuplicateKeyError

from app.banco import Documento
from app.dominio.escala import SituacaoDaEscala
from app.dominio.politicas import POLITICAS, NomeDaPolitica
from app.dominio.risco import CondicoesDoPorto
from app.repositorios.bercos import RepositorioDeBercos
from app.repositorios.escalas import RepositorioDeEscalas
from app.servicos.conversao import para_berco, para_escala
from app.servicos.erros import Conflito, DadosInvalidos, NaoEncontrado

# Até a etapa de clima e maré, o risco de todos os navios é NAO_AVALIADO
SEM_PREVISAO = CondicoesDoPorto(clima=None, mare=None)


class ServicoDeOperacao:
    """Fila, atracações e painel de um porto."""

    def __init__(self, escalas: RepositorioDeEscalas, bercos: RepositorioDeBercos) -> None:
        self._escalas = escalas
        self._bercos = bercos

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
        porto_id: str,
        escala_id: ObjectId,
        berco_id: ObjectId,
        politica: NomeDaPolitica | None,
        operador_id: ObjectId,
        agora: datetime,
    ) -> Documento:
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
        if SEM_PREVISAO.bloqueios(escala):
            raise Conflito("As condições do porto não permitem atracar este navio agora.")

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

    def fila(self, porto_id: str, politica: NomeDaPolitica) -> list[Documento]:
        """Fila na ordem da política, com o risco e o tempo estimado de cada navio."""
        return self._ordenar(self._escalas.listar(porto_id, SituacaoDaEscala.NA_FILA), politica)

    def painel(self, porto: Documento) -> dict[str, Any]:
        porto_id = porto["_id"]
        politica = NomeDaPolitica(porto["politica_padrao"])
        fila = self._escalas.listar(porto_id, SituacaoDaEscala.NA_FILA)
        atracadas = self._escalas.atracadas_por_berco(porto_id)
        bercos = self._bercos.listar(porto_id)
        sugestao = POLITICAS[politica].sugerir(
            [para_escala(escala) for escala in fila],
            [para_berco(berco, ocupado=berco["_id"] in atracadas) for berco in bercos],
            SEM_PREVISAO,
        )
        return {
            "porto": porto,
            "fila": self._ordenar(fila, politica),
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

    def _ordenar(self, fila: list[Documento], politica: NomeDaPolitica) -> list[Documento]:
        documentos = {str(escala["_id"]): escala for escala in fila}
        ordenada = POLITICAS[politica].ordenar(map(para_escala, fila), SEM_PREVISAO)
        return [
            {
                **documentos[escala.id],
                "risco": SEM_PREVISAO.status(escala),
                "tempo_estimado_h": escala.tempo_estimado_h,
            }
            for escala in ordenada
        ]

    def _buscar(self, porto_id: str, escala_id: ObjectId) -> Documento:
        escala = self._escalas.por_id(porto_id, escala_id)
        if escala is None:
            raise NaoEncontrado("Escala não encontrada.")
        return escala
