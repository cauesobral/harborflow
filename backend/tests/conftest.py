import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

# Usado quando MONGODB_URI não está definida: o MongoDB do compose.yaml
os.environ.setdefault("MONGODB_URI", "mongodb://localhost:27017")
os.environ["JWT_SEGREDO"] = "segredo-usado-apenas-nos-testes-automatizados"
os.environ["MONGODB_BANCO"] = "harborflow_teste"
os.environ["SITE_URL"] = "http://localhost:5173"

import httpx2
import pytest
from fastapi.testclient import TestClient
from pymongo.database import Database

from app.banco import Documento, criar_cliente
from app.colecoes import preparar_banco
from app.config import Config
from app.integracoes.correio import FalhaNoEnvio
from app.integracoes.fila import FalhaNaFila, FilaDeRelatorios, Tratar
from app.integracoes.open_meteo import URL_CLIMA, OpenMeteo
from app.integracoes.recaptcha import Recaptcha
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
        return httpx2.Client(transport=httpx2.MockTransport(self.responder))

    def responder(self, pedido: httpx2.Request) -> httpx2.Response:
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
        app.state.listas = {}
        # O .env do desenvolvedor pode ligar todos
        app.state.recaptcha = app.state.google = app.state.correio = app.state.fila = None
        yield cliente


class GoogleFalso:
    """Responde no lugar do reCAPTCHA. Só aceita a resposta `humano`."""

    def __init__(self) -> None:
        self.status = 200
        self.chave_recusada = False

    def recaptcha(self) -> Recaptcha:
        http = httpx2.Client(transport=httpx2.MockTransport(self.responder))
        return Recaptcha(http, "chave-do-site", "chave-secreta")

    def responder(self, pedido: httpx2.Request) -> httpx2.Response:
        if self.chave_recusada:
            dados = {"success": False, "error-codes": ["invalid-input-secret"]}
        else:
            dados = {"success": b"response=humano" in pedido.content}
        return httpx2.Response(self.status, json=dados)


class FilaFalsa(FilaDeRelatorios):
    """No lugar do RabbitMQ: guarda as mensagens na memória."""

    def __init__(self) -> None:
        self.mensagens: list[str] = []
        self.fora_do_ar = False

    def conferir(self) -> None:
        if self.fora_do_ar:
            raise FalhaNaFila("AMQPConnectionError")

    def publicar(self, relatorio_id: str) -> None:
        if self.fora_do_ar:
            raise FalhaNaFila("AMQPConnectionError")
        self.mensagens.append(relatorio_id)

    def esvaziar(self, tratar: Tratar, segundos: float) -> int:
        if self.fora_do_ar:
            raise FalhaNaFila("AMQPConnectionError")
        tratadas = 0
        while self.mensagens:
            mensagem = self.mensagens.pop(0)
            if not tratar(mensagem):
                self.mensagens.append(mensagem)
            tratadas += 1
        return tratadas


class CorreioFalso:
    def __init__(self) -> None:
        self.enviados: list[tuple[str, str]] = []
        self.assuntos: list[str] = []
        self.fora_do_ar = False

    def enviar(self, destinatario: str, assunto: str, texto: str, da_direita: bool = False) -> None:
        if self.fora_do_ar:
            raise FalhaNoEnvio("SMTPException")
        self.enviados.append((destinatario, texto))
        self.assuntos.append(assunto)


@pytest.fixture
def google(cliente: TestClient) -> GoogleFalso:
    """Liga o reCAPTCHA."""
    google = GoogleFalso()
    app.state.recaptcha = google.recaptcha()
    return google


@pytest.fixture
def correio(google: GoogleFalso) -> CorreioFalso:
    """Liga o reCAPTCHA e o e-mail."""
    app.state.correio = correio = CorreioFalso()
    return correio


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


@pytest.fixture
def operador(cliente: TestClient) -> TestClient:
    assert entrar(cliente, "marina") == 200
    return cliente


@pytest.fixture
def bercos(pronto: Database[Documento]) -> list[str]:
    """B2 e B10 em Santos: o primeiro aceita granel e contêineres; o segundo, só petróleo."""
    comum = {"porto_id": "santos", "comprimento_max_m": 300.0, "em_manutencao": False}
    resultado = pronto["bercos"].insert_many(
        [
            {**comum, "identificador": "B10", "tipos_carga": ["GRANEL_LIQUIDO"]},
            {**comum, "identificador": "B2", "tipos_carga": ["CONTEINERES", "GRANEL_SOLIDO"]},
        ]
    )
    b10, b2 = map(str, resultado.inserted_ids)
    return [b2, b10]
