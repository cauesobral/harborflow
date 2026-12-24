from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo.database import Database

from app.banco import Documento
from app.colecoes import preparar_banco
from app.main import app
from app.seguranca import criar_token, gerar_hash
from scripts.portos_iniciais import PORTOS_INICIAIS

SENHA = "maré-alta-123"
HASH = gerar_hash(SENHA)
ONTEM = datetime.now(UTC).replace(microsecond=0) - timedelta(days=1)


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


def id_de(banco: Database[Documento], nome: str) -> ObjectId:
    return banco["usuarios"].find_one({"nome_usuario": nome})["_id"]


def eventos(banco: Database[Documento]) -> list[str]:
    return [acesso["evento"] for acesso in banco["acessos"].find().sort("_id")]


def test_login_abre_a_sessao(cliente: TestClient, pronto: Database[Documento]) -> None:
    resposta = cliente.post("/api/v1/sessao", json={"nome_usuario": " Marina ", "senha": SENHA})

    assert resposta.status_code == 200
    assert resposta.json()["nome_usuario"] == "marina"
    assert "senha_hash" not in resposta.json()
    cookie = resposta.headers["set-cookie"].lower()
    assert all(atributo in cookie for atributo in ("httponly", "secure", "samesite=strict"))
    assert cliente.get("/api/v1/sessao").json()["porto_id"] == "santos"
    assert eventos(pronto) == ["LOGIN"]


def test_saida_apaga_o_cookie(cliente: TestClient, pronto: Database[Documento]) -> None:
    entrar(cliente, "marina")

    assert cliente.delete("/api/v1/sessao").status_code == 204
    assert cliente.get("/api/v1/sessao").status_code == 401
    assert eventos(pronto) == ["LOGIN", "SAIDA"]


def test_erro_nao_revela_se_o_usuario_existe(
    cliente: TestClient, pronto: Database[Documento]
) -> None:
    pronto["usuarios"].update_one({"nome_usuario": "marina"}, {"$set": {"ativo": False}})

    respostas = [
        cliente.post("/api/v1/sessao", json={"nome_usuario": nome, "senha": senha})
        for nome, senha in [("admin", "errada"), ("ninguem", "errada"), ("marina", SENHA)]
    ]

    assert {r.status_code for r in respostas} == {401}
    assert len({r.text for r in respostas}) == 1


def test_nome_digitado_errado_nao_e_gravado(
    cliente: TestClient, pronto: Database[Documento]
) -> None:
    entrar(cliente, "senha-no-campo-errado")

    assert "senha-no-campo-errado" not in str(pronto["acessos"].find_one())


@pytest.mark.parametrize("nome", ["marina", "ninguem"])
def test_cinco_falhas_bloqueiam_por_15_minutos(
    cliente: TestClient, pronto: Database[Documento], nome: str
) -> None:
    assert [entrar(cliente, nome, "errada") for _ in range(6)] == [401] * 5 + [429]
    assert entrar(cliente, nome) == 429
    assert entrar(cliente, "admin") == 200

    pronto["acessos"].update_many({}, {"$set": {"ocorrido_em": ONTEM}})
    assert entrar(cliente, nome) == (200 if nome == "marina" else 401)


def test_login_correto_zera_as_falhas(cliente: TestClient) -> None:
    for _ in range(2):
        assert [entrar(cliente, "marina", "errada") for _ in range(4)] == [401] * 4
        assert entrar(cliente, "marina") == 200


def test_tentativas_simultaneas_nao_passam_do_limite(cliente: TestClient) -> None:
    with ThreadPoolExecutor(20) as executor:
        status = list(executor.map(lambda _: entrar(cliente, "marina", "errada"), range(20)))

    assert set(status) <= {401, 429}
    assert status.count(401) <= 5


def test_token_invalido_e_recusado(cliente: TestClient, pronto: Database[Documento]) -> None:
    marina = id_de(pronto, "marina")
    agora = datetime.now(UTC)
    segredo = app.state.config.jwt_segredo.get_secret_value()
    invalidos = [
        "lixo",
        criar_token(marina, "outro-segredo-com-mais-de-32-caracteres", agora),
        criar_token(marina, segredo, agora - timedelta(hours=9)),
        criar_token(ObjectId(), segredo, agora),
        jwt.encode({"sub": str(marina), "iat": agora, "exp": agora + timedelta(1)}, "", "none"),
    ]

    for token in invalidos:
        resposta = cliente.get("/api/v1/sessao", headers={"cookie": f"sessao={token}"})
        assert resposta.status_code == 401


@pytest.mark.parametrize("campos", [{"ativo": False}, {"senha": "outra-senha-456"}])
def test_desativar_ou_trocar_a_senha_encerra_a_sessao(
    admin: TestClient, pronto: Database[Documento], campos: Documento
) -> None:
    marina = id_de(pronto, "marina")
    segredo = app.state.config.jwt_segredo.get_secret_value()
    token = criar_token(marina, segredo, datetime.now(UTC) - timedelta(minutes=1))

    assert admin.patch(f"/api/v1/usuarios/{marina}", json=campos).status_code == 200

    admin.cookies.clear()
    resposta = admin.get("/api/v1/sessao", headers={"cookie": f"sessao={token}"})
    assert resposta.status_code == 401


def test_sessao_vale_no_mesmo_segundo_da_troca_de_senha(
    admin: TestClient, pronto: Database[Documento]
) -> None:
    url = f"/api/v1/usuarios/{id_de(pronto, 'admin')}"
    assert admin.patch(url, json={"senha": "outra-senha-456"}).status_code == 200

    assert entrar(admin, "admin", "outra-senha-456") == 200
    assert admin.get("/api/v1/sessao").status_code == 200


@pytest.mark.parametrize(
    ("metodo", "rota"),
    [
        ("GET", "/usuarios"),
        ("POST", "/usuarios"),
        ("PATCH", f"/usuarios/{ObjectId()}"),
        ("GET", "/acessos"),
    ],
)
def test_cadastros_sao_so_do_administrador(cliente: TestClient, metodo: str, rota: str) -> None:
    assert cliente.request(metodo, f"/api/v1{rota}", json={}).status_code == 401
    entrar(cliente, "marina")
    assert cliente.request(metodo, f"/api/v1{rota}", json={}).status_code == 403


def test_administrador_cria_operador(admin: TestClient) -> None:
    novo = {"nome_usuario": "Paulo", "senha": "cais-do-porto", "porto_id": "suape"}

    criado = admin.post("/api/v1/usuarios", json=novo)

    assert criado.status_code == 201
    assert criado.json()["nome_usuario"] == "paulo"
    assert criado.json()["perfil"] == "OPERADOR"
    assert admin.post("/api/v1/usuarios", json=novo).status_code == 409
    nomes = [usuario["nome_usuario"] for usuario in admin.get("/api/v1/usuarios").json()]
    assert nomes == ["admin", "marina", "paulo"]
    assert entrar(admin, "paulo", "cais-do-porto") == 200


@pytest.mark.parametrize(
    "campos",
    [
        {"porto_id": None},
        {"porto_id": "atlantida"},
        {"senha": "curta"},
        {"nome_usuario": "com espaço"},
        {"perfil": "CHEFE"},
        {"ativo": False},
    ],
)
def test_cadastro_invalido_e_recusado(admin: TestClient, campos: Documento) -> None:
    base = {"nome_usuario": "paulo", "senha": "cais-do-porto", "porto_id": "suape"}

    resposta = admin.post("/api/v1/usuarios", json=base | campos)

    assert resposta.status_code == 422
    assert "curta" not in resposta.text


def test_alterar_perfil_e_porto(admin: TestClient, pronto: Database[Documento]) -> None:
    url = f"/api/v1/usuarios/{id_de(pronto, 'marina')}"

    assert admin.patch(url, json={"porto_id": "rio"}).json()["porto_id"] == "rio"
    promovida = admin.patch(url, json={"perfil": "ADMINISTRADOR"}).json()
    assert (promovida["perfil"], promovida["porto_id"]) == ("ADMINISTRADOR", None)
    assert admin.patch(url, json={"perfil": "OPERADOR"}).status_code == 422
    assert admin.patch(f"/api/v1/usuarios/{ObjectId()}", json={}).status_code == 404
    assert admin.patch("/api/v1/usuarios/123", json={}).status_code == 422


@pytest.mark.parametrize("campos", [{"ativo": False}, {"perfil": "OPERADOR", "porto_id": "rio"}])
def test_administrador_nao_se_tranca_para_fora(
    admin: TestClient, pronto: Database[Documento], campos: Documento
) -> None:
    resposta = admin.patch(f"/api/v1/usuarios/{id_de(pronto, 'admin')}", json=campos)

    assert resposta.status_code == 409


def test_historico_de_acessos(admin: TestClient, pronto: Database[Documento]) -> None:
    entrar(admin, "marina", "errada")
    entrar(admin, "ninguem", "errada")

    acessos = admin.get("/api/v1/acessos").json()
    assert [(a["nome_usuario"], a["evento"]) for a in acessos] == [
        (None, "FALHA"),
        ("marina", "FALHA"),
        ("admin", "LOGIN"),
    ]
    assert "conta" not in acessos[0]

    marina = id_de(pronto, "marina")
    da_marina = admin.get("/api/v1/acessos", params={"usuario_id": str(marina)}).json()
    assert [a["usuario_id"] for a in da_marina] == [str(marina)]
    segunda = admin.get("/api/v1/acessos", params={"pagina": 2, "limite": 2}).json()
    assert [a["nome_usuario"] for a in segunda] == ["admin"]
