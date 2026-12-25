from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any

from bson import ObjectId

from app.banco import Documento
from app.dominio.demurrage import Contrato
from app.dominio.escala import Escala, SituacaoDaEscala
from app.dominio.plano import Ocupacao, SemBerco, planejar
from app.dominio.politicas import POLITICAS, NomeDaPolitica
from app.dominio.simulacao import Cenario, NavioForaDoPlano, Situacao, simular
from app.repositorios.bercos import RepositorioDeBercos
from app.repositorios.escalas import RepositorioDeEscalas
from app.servicos.conversao import para_berco, para_escala, para_operacoes
from app.servicos.erros import Conflito


@dataclass(frozen=True, slots=True)
class PedidoDeSimulacao:
    escala_id: ObjectId
    atraso_h: float
    contrato: Contrato | None = None


class ServicoDePlano:
    """Previsão de uso dos berços e simulação de atrasos. Só lê o banco."""

    def __init__(self, escalas: RepositorioDeEscalas, bercos: RepositorioDeBercos) -> None:
        self._escalas = escalas
        self._bercos = bercos

    def ver(self, porto: Documento, agora: datetime) -> dict[str, Any]:
        """Quem está atracado, a fila e os navios esperados, cada um no berço previsto."""
        situacao = self.situacao(porto, agora)
        plano = planejar(situacao.navios, situacao.bercos, situacao.livre_em, agora)
        return _plano(situacao, [*situacao.atracados, *plano.ocupacoes], plano.sem_berco)

    def simular(
        self, porto: Documento, pedido: PedidoDeSimulacao, agora: datetime
    ) -> dict[str, Any]:
        situacao = self.situacao(porto, agora)
        try:
            simulacao = simular(
                situacao,
                str(pedido.escala_id),
                timedelta(hours=pedido.atraso_h),
                pedido.contrato,
            )
        except NavioForaDoPlano as erro:
            raise Conflito("Este navio não está no plano de berços.") from erro
        return {
            "nova_chegada": simulacao.nova_chegada,
            "mantido": _cenario(situacao, simulacao.mantido),
            "ajustado": simulacao.ajustado and _cenario(situacao, simulacao.ajustado),
        }

    def situacao(self, porto: Documento, agora: datetime) -> Situacao:
        """O porto agora, como o plano, a simulação e os alertas o veem."""
        porto_id = porto["_id"]
        bercos = [para_berco(documento) for documento in self._bercos.listar(porto_id)]
        por_id = {berco.id: berco for berco in bercos}
        return Situacao(
            atracados=[
                Ocupacao(
                    escala=para_escala(documento),
                    berco=por_id[str(berco_id)],
                    inicio=documento["atracacao"]["inicio"] or agora,
                    inicio_conhecido=documento["atracacao"]["inicio"] is not None,
                    fim=_saida_prevista(documento, agora),
                )
                for berco_id, documento in self._escalas.atracadas_por_berco(porto_id).items()
            ],
            fila=self._listar(porto_id, SituacaoDaEscala.NA_FILA),
            # Uma previsão que já passou sem o navio chegar conta a partir de agora
            esperados=[
                replace(escala, chegou_em=max(escala.chegou_em, agora))
                for escala in self._listar(porto_id, SituacaoDaEscala.ESPERADA)
            ],
            bercos=bercos,
            politica=POLITICAS[NomeDaPolitica(porto["politica_padrao"])],
            agora=agora,
        )

    def _listar(self, porto_id: str, situacao: SituacaoDaEscala) -> list[Escala]:
        return [para_escala(documento) for documento in self._escalas.listar(porto_id, situacao)]


def _saida_prevista(escala: Documento, agora: datetime) -> datetime:
    """Desconta do tempo estimado o que já foi trabalhado."""
    if escala["atracacao"].get("operacao_fim"):
        return agora
    trabalhadas = sum(operacao.horas(agora) for operacao in para_operacoes(escala))
    return agora + timedelta(hours=max(para_escala(escala).tempo_estimado_h - trabalhadas, 0))


def _entrada(ocupacao: Ocupacao) -> datetime | None:
    return ocupacao.inicio if ocupacao.inicio_conhecido else None


def _plano(
    situacao: Situacao, ocupacoes: Sequence[Ocupacao], sem_berco: Sequence[SemBerco] = ()
) -> dict[str, Any]:
    atracados = {ocupacao.escala.id for ocupacao in situacao.atracados}
    return {
        "calculado_em": situacao.agora,
        "bercos": [
            {
                "id": berco.id,
                "identificador": berco.identificador,
                "em_manutencao": berco.em_manutencao,
                "ocupacoes": [
                    {
                        "escala_id": ocupacao.escala.id,
                        "navio": ocupacao.escala.navio.nome,
                        "inicio": _entrada(ocupacao),
                        "fim": ocupacao.fim,
                        "atracado": ocupacao.escala.id in atracados,
                    }
                    for ocupacao in ocupacoes
                    if ocupacao.berco.id == berco.id
                ],
            }
            for berco in situacao.bercos
        ],
        "sem_berco": [
            {"escala_id": item.escala.id, "navio": item.escala.navio.nome, "motivo": item.motivo}
            for item in sem_berco
        ],
    }


def _cenario(situacao: Situacao, cenario: Cenario) -> dict[str, Any]:
    return {
        "outros_atrasados": cenario.outros_atrasados,
        "atraso_total_h": cenario.atraso_total_h,
        "demurrage": cenario.demurrage,
        "plano": _plano(situacao, [impacto.depois for impacto in cenario.impactos]),
        "impactos": [
            {
                "escala_id": impacto.depois.escala.id,
                "navio": impacto.depois.escala.navio.nome,
                "berco_antes": impacto.antes.berco.identificador,
                "berco_depois": impacto.depois.berco.identificador,
                "entrada_antes": _entrada(impacto.antes),
                "entrada_depois": _entrada(impacto.depois),
                "atraso_h": impacto.atraso_h,
                "demurrage": impacto.demurrage,
            }
            for impacto in sorted(cenario.impactos, key=lambda i: i.depois.inicio)
            if impacto.mudou
        ],
    }
