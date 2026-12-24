from typing import Annotated, Any

from fastapi import Depends, Request
from pymongo import MongoClient
from pymongo.database import Database

from app.config import Config

Documento = dict[str, Any]


def criar_cliente(config: Config) -> MongoClient[Documento]:
    """Cria o cliente do processo. A conexão só é aberta na primeira operação."""
    return MongoClient(
        config.mongodb_uri.get_secret_value(),
        serverSelectionTimeoutMS=config.mongodb_timeout_ms,
        tz_aware=True,
    )


def obter_banco(request: Request) -> Database[Documento]:
    return request.app.state.banco


Banco = Annotated[Database[Documento], Depends(obter_banco)]
