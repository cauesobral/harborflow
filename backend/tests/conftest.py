import os
from collections.abc import Iterator

# Usado quando MONGODB_URI não está definida: o MongoDB do compose.yaml
os.environ.setdefault("MONGODB_URI", "mongodb://localhost:27017")
os.environ["JWT_SEGREDO"] = "segredo-usado-apenas-nos-testes-automatizados"
os.environ["MONGODB_BANCO"] = "harborflow_teste"

import pytest
from pymongo.database import Database

from app.banco import Documento, criar_cliente
from app.config import Config


@pytest.fixture
def banco() -> Iterator[Database[Documento]]:
    """Banco de teste vazio, apagado antes e depois de cada teste."""
    config = Config()
    with criar_cliente(config) as cliente:
        cliente.drop_database(config.mongodb_banco)
        yield cliente[config.mongodb_banco]
        cliente.drop_database(config.mongodb_banco)
