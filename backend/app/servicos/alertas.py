from datetime import datetime
from typing import Any

from app.banco import Documento
from app.dominio.alertas import (
    CaladoAcimaDoLimite,
    ConflitoDeBerco,
    MudancaNaChegada,
    calados_acima_do_limite,
    conflitos_de_berco,
    mudanca_na_chegada,
)
from app.dominio.escala import SituacaoDaEscala
from app.dominio.simulacao import Situacao
from app.repositorios.escalas import RepositorioDeEscalas
from app.servicos.conversao import (
    diferencas_do_anuncio,
    para_escala,
    para_mare,
    para_previsao_anterior,
)
from app.servicos.plano import ServicoDePlano
from app.servicos.previsao import ServicoDePrevisao


class ServicoDeAlertas:
    """Alertas de um porto, calculados a cada consulta.

    Não há o que gravar nem apagar: um alerta some quando o problema deixa de existir. O `id` só
    muda se o problema for outro, e com ele o site sabe quais a pessoa já viu.
    """

    def __init__(
        self,
        planos: ServicoDePlano,
        escalas: RepositorioDeEscalas,
        previsoes: ServicoDePrevisao,
    ) -> None:
        self._planos = planos
        self._escalas = escalas
        self._previsoes = previsoes

    def listar(self, porto: Documento, agora: datetime) -> dict[str, Any]:
        situacao = self._planos.situacao(porto, agora)
        mares = {
            hora: para_mare(porto, mare)
            for hora, mare in self._previsoes.mares(porto, agora).items()
        }
        return {
            "conflitos": [_conflito(c) for c in conflitos_de_berco(situacao)],
            "calados": [_calado(c) for c in calados_acima_do_limite(situacao, mares)],
            "chegadas": [_chegada(m) for m in self._mudancas(porto["_id"], situacao)],
        }

    def _mudancas(self, porto_id: str, situacao: Situacao) -> list[MudancaNaChegada]:
        mudancas = [
            mudanca_na_chegada(
                situacao,
                para_escala(documento),
                para_previsao_anterior(documento),
                diferencas_do_anuncio(documento).get("chegada_prevista"),
            )
            for documento in self._escalas.listar(porto_id, SituacaoDaEscala.ESPERADA)
        ]
        return sorted(filter(None, mudancas), key=lambda m: min(m.de, m.para))


def _conflito(conflito: ConflitoDeBerco) -> dict[str, Any]:
    berco, escala = conflito.chegando.berco, conflito.chegando.escala
    return {
        "id": f"conflito:{berco.id}:{escala.id}",
        "berco": berco.identificador,
        "escala_id": escala.id,
        "navio": escala.navio.nome,
        "chegada": escala.chegou_em,
        "ocupante": conflito.ocupante.escala.navio.nome,
        "ocupante_sai_em": conflito.ocupante.fim,
        "espera_h": conflito.espera.total_seconds() / 3600,
    }


def _calado(alerta: CaladoAcimaDoLimite) -> dict[str, Any]:
    escala = alerta.escala
    return {
        "id": f"calado:{escala.id}:{alerta.limitado_por}:{escala.calado_m}",
        "escala_id": escala.id,
        "navio": escala.navio.nome,
        "calado_m": escala.calado_m,
        "maximo_m": alerta.maximo_m,
        "limitado_por": alerta.limitado_por,
        "passa_em": alerta.passa_em,
    }


def _chegada(mudanca: MudancaNaChegada) -> dict[str, Any]:
    escala = mudanca.escala
    return {
        "id": f"chegada:{escala.id}:{mudanca.para.isoformat()}",
        "escala_id": escala.id,
        "navio": escala.navio.nome,
        "de": mudanca.de,
        "para": mudanca.para,
        "aplicada": mudanca.aplicada,
        "arrastados": mudanca.arrastados,
    }
