import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

# Usado quando MONGODB_URI não está definida: o MongoDB do compose.yaml
os.environ.setdefault("MONGODB_URI", "mongodb://localhost:27017")
os.environ["JWT_SEGREDO"] = "segredo-usado-apenas-nos-testes-automatizados"
os.environ["MONGODB_BANCO"] = "harborflow_teste"

import pytest
from fastapi.testclient import TestClient
from pymongo.database import Database

from app.banco import Documento, criar_cliente
from app.colecoes import preparar_banco
from app.config import Config
from app.main import app
from app.seguranca import gerar_hash
from scripts.portos_iniciais import PORTOS_INICIAIS

SENHA = "maré-alta-123"
HASH = gerar_hash(SENHA)
ONTEM = datetime.now(UTC).replace(microsecond=0) - timedelta(days=1)


@pytest.fixture
def banco() -> Iterator[Database[Documento]]:
    """Banco de teste vazio, apagado antes e depois de cada teste."""
    config = Config()
    with criar_cliente(config) as cliente:
        cliente.drop_database(config.mongodb_banco)
        yield cliente[config.mongodb_banco]
        cliente.drop_database(config.mongodb_banco)


@pytest.fixture
def pronto(banco: Database[Documento]) -> Database[Documento]:
    preparar_banco(banco)
    banco["portos"].insert_many(PORTOS_INICIAIS)
    comum = {"senha_hash": HASH, "senha_definida_em": ONTEM, "ativo": True, "criado_em": ONTEM}
    banco["usuarios"].insert_many(
        [
            {"nome_usuario": "admin", "perfil": "ADMINISTRADOR", "porto_id": None, **comum},
            {"nome_usuario": "marina", "perfil": "OPERADOR", "porto_id": "santos", **comum},
        ]
    )
    return banco


@pytest.fixture
def cliente(pronto: Database[Documento]) -> Iterator[TestClient]:
    # https: o cookie da sessão é Secure
    with TestClient(app, base_url="https://testserver") as cliente:
        yield cliente


def entrar(cliente: TestClient, nome: str, senha: str = SENHA) -> int:
    corpo = {"nome_usuario": nome, "senha": senha}
    return cliente.post("/api/v1/sessao", json=corpo).status_code


@pytest.fixture
def admin(cliente: TestClient) -> TestClient:
    assert entrar(cliente, "admin") == 200
    return cliente
