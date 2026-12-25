from collections.abc import Mapping
from datetime import datetime
from typing import Any

from bson import ObjectId

from app.banco import Documento
from app.dominio.berco import Berco
from app.dominio.escala import SituacaoDaEscala
from app.dominio.impedimentos import SemSugestao, explicar
from app.dominio.politicas import POLITICAS, NomeDaPolitica
from app.dominio.risco import CondicoesDoPorto
from app.repositorios.bercos import RepositorioDeBercos
from app.repositorios.escalas import FiltroDoHistorico, RepositorioDeEscalas
from app.repositorios.importacoes import RepositorioDeImportacoes
from app.servicos.cobertura import cobertura_do_porto
from app.servicos.conversao import (
    com_andamento,
    com_ocupantes,
    para_berco,
    para_condicoes,
    para_escala,
)
from app.servicos.previsao import ServicoDePrevisao


class ServicoDeConsultas:
    """O que as telas de um porto mostram: painel, fila e histórico. Não altera nenhuma escala."""

    def __init__(
        self,
        escalas: RepositorioDeEscalas,
        bercos: RepositorioDeBercos,
        previsoes: ServicoDePrevisao,
        importacoes: RepositorioDeImportacoes,
    ) -> None:
        self._escalas = escalas
        self._bercos = bercos
        self._previsoes = previsoes
        self._importacoes = importacoes

    def listar(
        self, porto_id: str, situacao: SituacaoDaEscala, pular: int, limite: int
    ) -> list[Documento]:
        return _com_andamento(self._escalas.listar(porto_id, situacao, pular, limite))

    def historico(
        self, porto_id: str, filtro: FiltroDoHistorico, pular: int, limite: int
    ) -> dict[str, Any]:
        escalas, total = self._escalas.historico(porto_id, filtro, pular, limite)
        return {"total": total, "escalas": _com_andamento(escalas)}

    def opcoes_do_historico(self, porto_id: str) -> dict[str, Any]:
        return {
            "navios": self._escalas.navios_do_historico(porto_id),
            "bercos": self._bercos.listar(porto_id),
            "cobertura": cobertura_do_porto(porto_id, self._escalas, self._importacoes),
        }

    def fila(self, porto: Documento, politica: NomeDaPolitica, agora: datetime) -> list[Documento]:
        """Fila na ordem da política, com o risco e o tempo estimado de cada navio."""
        porto_id = porto["_id"]
        fila = self._escalas.listar(porto_id, SituacaoDaEscala.NA_FILA)
        atracadas = self._escalas.atracadas_por_berco(porto_id)
        bercos = _para_bercos(self._bercos.listar(porto_id), atracadas)
        condicoes = para_condicoes(porto, *self._previsoes.obter(porto, agora))
        return _ordenar(fila, politica, condicoes, bercos)

    def painel(self, porto: Documento, agora: datetime) -> dict[str, Any]:
        porto_id = porto["_id"]
        politica = NomeDaPolitica(porto["politica_padrao"])
        fila = self._escalas.listar(porto_id, SituacaoDaEscala.NA_FILA)
        atracadas = self._escalas.atracadas_por_berco(porto_id)
        bercos = self._bercos.listar(porto_id)
        bercos_do_dominio = _para_bercos(bercos, atracadas)
        clima, mare = self._previsoes.obter(porto, agora)
        condicoes = para_condicoes(porto, clima, mare)
        escalas = [para_escala(escala) for escala in fila]
        sugestao = POLITICAS[politica].sugerir(escalas, bercos_do_dominio, condicoes)
        return {
            "porto": porto,
            "clima": clima
            and condicoes.clima
            and {
                "vento_ms": condicoes.clima.vento_ms,
                "chuva_mm": condicoes.clima.chuva_mm,
                "cargas_paradas": condicoes.clima.cargas_paradas,
                "nivel": condicoes.clima.nivel.name,
                "obtido_em": clima["obtido_em"],
            },
            "mare": mare
            and condicoes.mare
            and {
                "altura_m": condicoes.mare.altura_m,
                "profundidade_disponivel_m": condicoes.mare.profundidade_disponivel_m,
                "calado_maximo_m": condicoes.mare.calado_maximo_m,
                "nivel": condicoes.mare.nivel.name,
                "obtido_em": mare["obtido_em"],
            },
            "fila": _ordenar(fila, politica, condicoes, bercos_do_dominio),
            "esperadas": _com_andamento(self._escalas.listar(porto_id, SituacaoDaEscala.ESPERADA)),
            "bercos": com_ocupantes(bercos, atracadas),
            "sugestao": sugestao
            and {
                "escala_id": sugestao[0].id,
                "navio": sugestao[0].navio.nome,
                "berco_id": sugestao[1].id,
                "berco": sugestao[1].identificador,
                "politica": politica,
            },
            "sem_sugestao": None
            if sugestao or not fila
            else _sem_sugestao(
                explicar(POLITICAS[politica].ordenar(escalas), bercos_do_dominio, condicoes)
            ),
        }


def _sem_sugestao(explicacao: SemSugestao) -> dict[str, Any]:
    perto = explicacao.mais_perto
    return {
        "impedimentos": [
            {"tipo": tipo, "navios": navios} for tipo, navios in explicacao.navios.items()
        ],
        "mais_perto": perto
        and {
            "escala_id": perto.escala.id,
            "navio": perto.escala.navio.nome,
            "faltas": perto.faltas,
            "berco": perto.berco and perto.berco.identificador,
        },
    }


def _com_andamento(escalas: list[Documento]) -> list[Documento]:
    return [com_andamento(escala) for escala in escalas]


def _para_bercos(bercos: list[Documento], atracadas: Mapping[ObjectId, Documento]) -> list[Berco]:
    return [para_berco(berco, ocupado=berco["_id"] in atracadas) for berco in bercos]


def _ordenar(
    fila: list[Documento],
    politica: NomeDaPolitica,
    condicoes: CondicoesDoPorto,
    bercos: list[Berco],
) -> list[Documento]:
    documentos = {str(escala["_id"]): escala for escala in fila}
    escalas = [para_escala(escala) for escala in fila]
    regra = POLITICAS[politica]
    return [
        {
            **com_andamento(documentos[escala.id]),
            "risco": condicoes.status(escala),
            "bloqueios": [evento.fonte for evento in condicoes.bloqueios(escala)],
            "cabe_no_porto": any(berco.comporta(escala) for berco in bercos),
            "bercos_livres": [berco.id for berco in bercos if berco.aceita(escala)],
            "anuencias_pendentes": escala.anuencias_pendentes,
            "exige_motivo_em": [
                berco.id
                for berco in bercos
                if berco.aceita(escala) and regra.preteridos(escala, berco, escalas, condicoes)
            ],
            "tempo_estimado_h": escala.tempo_estimado_h,
        }
        for escala in regra.ordenar(escalas)
    ]
