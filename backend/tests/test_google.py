import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey, generate_private_key
from fastapi.testclient import TestClient
from jwt.algorithms import RSAAlgorithm
from pymongo.database import Database

from app.banco import Documento
from app.config import Config
from app.integracoes.google import Google, criar_google
from app.main import app
from app.servicos.google import sugerir_nome
from tests.conftest import SENHA, CorreioFalso, entrar

CLIENTE_ID = "harborflow.apps.googleusercontent.com"
CHAVE = generate_private_key(public_exponent=65537, key_size=2048)
OUTRA_CHAVE = generate_private_key(public_exponent=65537, key_size=2048)


def credencial(chave: RSAPrivateKey = CHAVE, **campos: Any) -> str:
    agora = datetime.now(UTC)
    dados = {
        "iss": "https://accounts.google.com",
        "aud": CLIENTE_ID,
        "sub": "1001",
        "email": "Lia.Reis+porto@gmail.com",
        "email_verified": True,
        "iat": agora,
        "exp": agora + timedelta(hours=1),
        **campos,
    }
    return jwt.encode(dados, chave, "RS256", headers={"kid": "chave-1"})


@pytest.fixture(autouse=True)
def entrada(cliente: TestClient, monkeypatch: pytest.MonkeyPatch) -> Google:
    """Liga a entrada com o Google, com chaves públicas locais."""
    google = Google(CLIENTE_ID)
    publica = json.loads(RSAAlgorithm.to_jwk(CHAVE.public_key()))
    chaves = {"keys": [{**publica, "kid": "chave-1", "use": "sig", "alg": "RS256"}]}
    monkeypatch.setattr(google._chaves, "fetch_data", lambda: chaves)
    app.state.google = google
    return google


def pelo_google(cliente: TestClient, senha: str | None = None, **campos: Any) -> Any:
    corpo = {"credencial": credencial(**campos)} | ({"senha": senha} if senha else {})
    return cliente.post("/api/v1/sessao/google", json=corpo)


def test_primeira_entrada_cria_conta_so_para_consulta(
    cliente: TestClient, pronto: Database[Documento]
) -> None:
    resposta = pelo_google(cliente)

    assert resposta.status_code == 200
    dados = resposta.json()
    assert (dados["nome_usuario"], dados["email"]) == ("lia.reis", "lia.reis+porto@gmail.com")
    assert (dados["perfil"], dados["porto_id"]) == ("CONSULTA", None)
    assert cliente.get("/api/v1/sessao").json()["id"] == dados["id"]
    assert cliente.post("/api/v1/portos/paranagua/escalas").status_code == 403
    assert pronto["acessos"].find_one()["evento"] == "LOGIN"


def test_entradas_seguintes_usam_a_mesma_conta_mesmo_com_outro_email(cliente: TestClient) -> None:
    primeira = pelo_google(cliente).json()["id"]

    segunda = pelo_google(cliente, email="lia@example.com").json()["id"]

    assert segunda == primeira


def test_cliques_simultaneos_criam_uma_so_conta(
    cliente: TestClient, pronto: Database[Documento]
) -> None:
    with ThreadPoolExecutor(6) as executor:
        respostas = list(executor.map(lambda _: pelo_google(cliente), range(6)))

    assert {r.status_code for r in respostas} == {200}
    assert len({r.json()["id"] for r in respostas}) == 1
    assert pronto["usuarios"].count_documents({"google_id": "1001"}) == 1


def test_nome_ja_usado_ganha_um_numero(cliente: TestClient) -> None:
    nome = pelo_google(cliente, email="marina@gmail.com").json()["nome_usuario"]

    assert nome.startswith("marina-")


def test_conta_do_google_nao_entra_com_senha_ate_definir_uma(
    cliente: TestClient, correio: CorreioFalso
) -> None:
    pelo_google(cliente)
    app.state.recaptcha, recaptcha = None, app.state.recaptcha
    assert entrar(cliente, "lia.reis", "qualquer-senha") == 401
    app.state.recaptcha = recaptcha

    corpo = {"email": "lia.reis+porto@gmail.com", "recaptcha": "humano"}
    cliente.post("/api/v1/contas/recuperacao", json=corpo)
    codigo = correio.enviados[0][1].split("nova-senha#")[1].split()[0]
    corpo = {"token": codigo, "senha": "senha-nova-123"}
    assert cliente.post("/api/v1/contas/nova-senha", json=corpo).status_code == 200

    app.state.recaptcha = None
    assert entrar(cliente, "lia.reis", "senha-nova-123") == 200
    assert pelo_google(cliente).json()["nome_usuario"] == "lia.reis"


# Conta que já existe com o mesmo e-mail


@pytest.fixture
def marina(pronto: Database[Documento]) -> dict[str, str]:
    pronto["usuarios"].update_one(
        {"nome_usuario": "marina"}, {"$set": {"email": "marina@example.com"}}
    )
    return {"email": "Marina@example.com"}


def test_conta_existente_so_e_ligada_com_a_senha(
    cliente: TestClient, marina: dict[str, str], pronto: Database[Documento]
) -> None:
    sem_senha = pelo_google(cliente, **marina)
    assert sem_senha.status_code == 409
    assert "marina@example.com" in sem_senha.json()["detail"]
    assert pelo_google(cliente, "senha-errada", **marina).status_code == 401
    assert cliente.get("/api/v1/sessao").status_code == 401
    assert pronto["usuarios"].count_documents({"google_id": {"$type": "string"}}) == 0

    ligada = pelo_google(cliente, SENHA, **marina)

    assert (ligada.status_code, ligada.json()["perfil"]) == (200, "OPERADOR")
    assert pelo_google(cliente, **marina).json()["nome_usuario"] == "marina"
    assert entrar(cliente, "marina") == 200


def test_ligar_a_conta_respeita_o_limite_de_falhas(
    cliente: TestClient, marina: dict[str, str]
) -> None:
    status = [pelo_google(cliente, "senha-errada", **marina).status_code for _ in range(6)]

    assert status == [401] * 5 + [429]
    assert pelo_google(cliente, SENHA, **marina).status_code == 429


def test_email_ligado_a_outra_conta_do_google_e_recusado(
    cliente: TestClient, marina: dict[str, str]
) -> None:
    pelo_google(cliente, SENHA, **marina)

    assert pelo_google(cliente, SENHA, sub="2002", **marina).status_code == 422


def test_conta_desativada_nao_entra(cliente: TestClient, pronto: Database[Documento]) -> None:
    pelo_google(cliente)
    cliente.cookies.clear()
    pronto["usuarios"].update_one({"google_id": "1001"}, {"$set": {"ativo": False}})

    assert pelo_google(cliente).status_code == 403
    assert cliente.get("/api/v1/sessao").status_code == 401


# Conferência da credencial


@pytest.mark.parametrize(
    "campos",
    [
        {"aud": "outro-site.apps.googleusercontent.com"},
        {"iss": "https://example.com"},
        {"exp": datetime.now(UTC) - timedelta(minutes=1)},
        {"email_verified": False},
        {"chave": OUTRA_CHAVE},
    ],
)
def test_credencial_invalida_e_recusada(
    cliente: TestClient, pronto: Database[Documento], campos: dict[str, Any]
) -> None:
    assert pelo_google(cliente, **campos).status_code == 401
    assert pronto["usuarios"].count_documents({}) == 2


def test_credencial_que_nao_e_um_token_e_recusada(cliente: TestClient) -> None:
    resposta = cliente.post("/api/v1/sessao/google", json={"credencial": "inventada"})

    assert resposta.status_code == 401


def test_google_fora_do_ar(
    cliente: TestClient, entrada: Google, monkeypatch: pytest.MonkeyPatch
) -> None:
    def falhar() -> None:
        raise jwt.PyJWKClientConnectionError("sem rede")

    monkeypatch.setattr(entrada._chaves, "fetch_data", falhar)

    assert pelo_google(cliente).status_code == 503


def test_so_liga_com_o_id_do_cliente(cliente: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    assert cliente.get("/api/v1/contas/opcoes").json()["google_cliente_id"] == CLIENTE_ID
    monkeypatch.setenv("GOOGLE_CLIENTE_ID", "")
    app.state.google = criar_google(Config(_env_file=None))

    assert app.state.google is None
    assert cliente.get("/api/v1/contas/opcoes").json()["google_cliente_id"] is None
    assert pelo_google(cliente).status_code == 503


@pytest.mark.parametrize(
    ("email", "nome"),
    [
        ("Ana.Souza+x@gmail.com", "ana.souza"),
        ("jo@example.com", "usuario"),
        (f"{'a' * 60}@example.com", "a" * 30),
        ("o'neil@example.com", "oneil"),
    ],
)
def test_nome_sugerido_segue_as_regras_do_cadastro(email: str, nome: str) -> None:
    assert sugerir_nome(email) == nome
