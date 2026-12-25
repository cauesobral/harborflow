from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.banco import criar_cliente
from app.config import Config
from app.integracoes.correio import criar_correio
from app.integracoes.fila import criar_fila
from app.integracoes.google import criar_google
from app.integracoes.listas_de_navios import criar_listas
from app.integracoes.open_meteo import OpenMeteo, criar_cliente_http
from app.integracoes.recaptcha import criar_recaptcha
from app.repositorios.previsoes import RepositorioDePrevisoes
from app.rotas import (
    alertas,
    bercos,
    conta,
    contas,
    importacao,
    operacao,
    portos,
    relatorios,
    saude,
    sessao,
    usuarios,
)
from app.rotas.erros import registrar_erros
from app.servicos.previsao import ServicoDePrevisao


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI) -> AsyncIterator[None]:
    config = Config()
    with criar_cliente(config) as cliente, criar_cliente_http() as http:
        banco = cliente[config.mongodb_banco]
        app.state.config = config
        app.state.banco = banco
        app.state.previsoes = ServicoDePrevisao(RepositorioDePrevisoes(banco), OpenMeteo(http))
        app.state.listas = criar_listas(http)
        app.state.recaptcha = criar_recaptcha(config, http)
        app.state.google = criar_google(config)
        app.state.correio = criar_correio(config)
        app.state.fila = criar_fila(config)
        yield


app = FastAPI(title="HarborFlow", version="0.1.0", lifespan=ciclo_de_vida)
registrar_erros(app)
for modulo in (
    saude,
    sessao,
    contas,
    conta,
    usuarios,
    portos,
    bercos,
    operacao,
    alertas,
    importacao,
    relatorios,
):
    app.include_router(modulo.rotas, prefix="/api/v1")
