from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.banco import criar_cliente
from app.config import Config
from app.rotas import bercos, operacao, portos, saude, sessao, usuarios
from app.rotas.erros import registrar_erros


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI) -> AsyncIterator[None]:
    config = Config()
    with criar_cliente(config) as cliente:
        app.state.config = config
        app.state.banco = cliente[config.mongodb_banco]
        yield


app = FastAPI(title="HarborFlow", version="0.1.0", lifespan=ciclo_de_vida)
registrar_erros(app)
for modulo in (saude, sessao, usuarios, portos, bercos, operacao):
    app.include_router(modulo.rotas, prefix="/api/v1")
