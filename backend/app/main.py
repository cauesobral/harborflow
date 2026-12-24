from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.banco import criar_cliente
from app.config import Config
from app.rotas import saude


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI) -> AsyncIterator[None]:
    config = Config()
    with criar_cliente(config) as cliente:
        app.state.banco = cliente[config.mongodb_banco]
        yield


app = FastAPI(title="HarborFlow", version="0.1.0", lifespan=ciclo_de_vida)
app.include_router(saude.rotas, prefix="/api/v1")
