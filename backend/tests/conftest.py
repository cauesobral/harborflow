import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

# Usado quando MONGODB_URI não está definida: o MongoDB do compose.yaml
os.environ.setdefault("MONGODB_URI", "mongodb://localhost:27017")
os.environ["JWT_SEGREDO"] = "segredo-usado-apenas-nos-testes-automatizados"
os.environ["MONGODB_BANCO"] = "harborflow_teste"

import httpx2
import pytest
from fastapi.testclient import TestClient
from pymongo.database import Database

from app.banco import Documento, criar_cliente
from app.colecoes import preparar_banco
from app.config import Config
from app.integracoes.open_meteo import URL_CLIMA, OpenMeteo
from app.main import app
from app.repositorios.previsoes import RepositorioDePrevisoes
from app.seguranca import gerar_hash
from app.servicos.previsao import ServicoDePrevisao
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


class OpenMeteoFalsa:
    """Responde no lugar da Open-Meteo. Um dado None simula a API fora do ar."""

    def __init__(self) -> None:
        self.vento_ms: float | None = None
        self.chuva_mm: float | None = 0.0
        self.mare_m: float | None = None
        self.consultas = 0

    def servico(self, banco: Database[Documento]) -> ServicoDePrevisao:
        return ServicoDePrevisao(RepositorioDePrevisoes(banco), OpenMeteo(self.cliente_http()))

    def cliente_http(self) -> httpx2.Client:
        return httpx2.Client(transport=httpx2.MockTransport(self._responder))

    def _responder(self, pedido: httpx2.Request) -> httpx2.Response:
        self.consultas += 1
        if str(pedido.url).startswith(URL_CLIMA):
            dados = {"wind_speed_10m": self.vento_ms, "precipitation": self.chuva_mm}
        else:
            dados = {"sea_level_height_msl": self.mare_m}
        if None in dados.values():
            return httpx2.Response(429, json={"error": True, "reason": "limite"})
        inicio = int(datetime.now(UTC).timestamp()) // 3600 * 3600
        horas = [inicio + 3600 * i for i in range(-1, 24)]  # a hora pode virar no meio do teste
        series = {campo: [valor] * 25 for campo, valor in dados.items()}
        return httpx2.Response(200, json={"hourly": {"time": horas, **series}})


@pytest.fixture
def open_meteo() -> OpenMeteoFalsa:
    return OpenMeteoFalsa()


@pytest.fixture
def cliente(pronto: Database[Documento], open_meteo: OpenMeteoFalsa) -> Iterator[TestClient]:
    # https: o cookie da sessão é Secure
    with TestClient(app, base_url="https://testserver") as cliente:
        app.state.previsoes = open_meteo.servico(pronto)
        yield cliente


def entrar(cliente: TestClient, nome: str, senha: str = SENHA) -> int:
    corpo = {"nome_usuario": nome, "senha": senha}
    return cliente.post("/api/v1/sessao", json=corpo).status_code


@pytest.fixture
def visitante(cliente: TestClient, pronto: Database[Documento]) -> TestClient:
    pronto["usuarios"].insert_one(
        {
            "nome_usuario": "visitante",
            "perfil": "VISITANTE",
            "porto_id": None,
            "senha_hash": HASH,
            "senha_definida_em": ONTEM,
            "ativo": True,
            "criado_em": ONTEM,
        }
    )
    assert cliente.post("/api/v1/sessao/visitante").status_code == 200
    return cliente


@pytest.fixture
def admin(cliente: TestClient) -> TestClient:
    assert entrar(cliente, "admin") == 200
    return cliente
