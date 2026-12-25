"""Mede cada requisição HTTP, no papel do Actuator com o Micrometer no Spring."""

from time import perf_counter

from prometheus_client import (
    CollectorRegistry,
    Histogram,
    ProcessCollector,
    disable_created_metrics,
)
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# Ficam na memória: só servem onde a API é um processo sempre ligado, não na Vercel
disable_created_metrics()
DO_PROCESSO = CollectorRegistry()
ProcessCollector(registry=DO_PROCESSO)
DURACAO = Histogram(
    "harborflow_http_duracao_seconds",
    "Duração das requisições, com a quantidade em _count",
    ["metodo", "rota", "status"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30),
    registry=DO_PROCESSO,
)
METODOS = frozenset({"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"})


class MedidorDeRequisicoes:
    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        status = 500  # se o erro escapar, quem responde 500 é o servidor

        async def anotar_status(mensagem: Message) -> None:
            nonlocal status
            if mensagem["type"] == "http.response.start":
                status = mensagem["status"]
            await send(mensagem)

        inicio = perf_counter()
        try:
            await self._app(scope, receive, anotar_status)
        finally:
            DURACAO.labels(_metodo(scope), _rota(scope), status).observe(perf_counter() - inicio)


def _metodo(scope: Scope) -> str:
    return scope["method"] if scope["method"] in METODOS else "OUTRO"


def _rota(scope: Scope) -> str:
    """O modelo da rota, sem `/api/v1`. Com o endereço real, cada id criaria outra série."""
    return getattr(scope.get("route"), "path", "desconhecida")
