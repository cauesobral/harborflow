from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.banco import criar_cliente
from app.config import Config
from app.integracoes.open_meteo import OpenMeteo, criar_cliente_http
from app.repositorios.previsoes import RepositorioDePrevisoes
from app.rotas import bercos, operacao, portos, saude, sessao, usuarios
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
        yield


app = FastAPI(title="HarborFlow", version="0.1.0", lifespan=ciclo_de_vida)
registrar_erros(app)
for modulo in (saude, sessao, usuarios, portos, bercos, operacao):
    app.include_router(modulo.rotas, prefix="/api/v1")
