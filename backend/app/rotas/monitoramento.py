from datetime import UTC, datetime
from secrets import compare_digest
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Response
from prometheus_client import CollectorRegistry, generate_latest
from prometheus_client.exposition import CONTENT_TYPE_PLAIN_0_0_4

from app.banco import Banco
from app.config import Config
from app.dependencias import Portos, ProcessaNaApi, Situacoes, obter_config
from app.esquemas.situacao import SituacaoSaida
from app.repositorios.monitoramento import RepositorioDeMonitoramento
from app.requisicoes import DO_PROCESSO
from app.servicos.erros import NaoAutenticado, NaoEncontrado
from app.servicos.metricas import ColetorDoSistema

rotas = APIRouter(tags=["monitoramento"])


@rotas.get("/situacao", response_model=SituacaoSaida)
def ver_situacao(situacoes: Situacoes) -> Any:
    """Situação de cada parte do sistema, aberta a todos. Verificada uma vez por minuto."""
    return situacoes.obter(datetime.now(UTC))


def conferir_token(
    config: Annotated[Config, Depends(obter_config)],
    authorization: Annotated[str, Header()] = "",
) -> None:
    if config.metricas_token is None:
        raise NaoEncontrado("As métricas estão desligadas.")
    esperado = f"Bearer {config.metricas_token.get_secret_value()}"
    if not compare_digest(authorization.encode(), esperado.encode()):
        raise NaoAutenticado("Token inválido.")


@rotas.get("/metricas", include_in_schema=False, dependencies=[Depends(conferir_token)])
def ver_metricas(
    situacoes: Situacoes, banco: Banco, portos: Portos, na_vercel: ProcessaNaApi
) -> Response:
    """Métricas no formato do Prometheus, para quem tem o token."""
    sistema = CollectorRegistry()
    sistema.register(
        ColetorDoSistema(situacoes, RepositorioDeMonitoramento(banco), portos, datetime.now(UTC))
    )
    texto = generate_latest(sistema)
    if not na_vercel:
        texto += generate_latest(DO_PROCESSO)
    return Response(texto, headers={"Content-Type": CONTENT_TYPE_PLAIN_0_0_4})
