"""Cabeçalhos de segurança da API. Os do site ficam em `vercel.json` e `nginx.conf`."""

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

CABECALHOS = {
    # Dados de quem está conectado não podem ficar guardados no navegador nem no caminho
    "Cache-Control": "no-store",
    # Uma resposta da API nunca é uma página: se for aberta como uma, não executa nada
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}


class CabecalhosDeSeguranca:
    """Não mexe em `/docs`, que só existe em desenvolvimento e carrega scripts de fora."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            await self._app(scope, receive, send)
            return

        async def incluir(mensagem: Message) -> None:
            if mensagem["type"] == "http.response.start":
                cabecalhos = MutableHeaders(scope=mensagem)
                for nome, valor in CABECALHOS.items():
                    cabecalhos.setdefault(nome, valor)  # a rota pode definir o próprio
            await send(mensagem)

        await self._app(scope, receive, incluir)
