import re
import smtplib
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo.database import Database

from app.banco import Documento
from app.config import Config
from app.integracoes.correio import Correio, FalhaNoEnvio, criar_correio
from app.main import app
from app.seguranca import criar_token
from tests.conftest import SENHA, CorreioFalso, GoogleFalso, entrar

CONTA = {
    "nome_usuario": "Joana",
    "email": "Joana@Example.com",
    "senha": "cais-do-porto",
    "recaptcha": "humano",
}


def pedir(cliente: TestClient, email: str = "marina@example.com") -> int:
    corpo = {"email": email, "recaptcha": "humano"}
    return cliente.post("/api/v1/contas/recuperacao", json=corpo).status_code


def codigo_de(correio: CorreioFalso) -> str:
    achado = re.search(r"http://localhost:5173/nova-senha#(\S+)", correio.enviados[-1][1])
    assert achado
    return achado[1]


def trocar(cliente: TestClient, codigo: str, senha: str = "senha-nova-123") -> int:
    corpo = {"token": codigo, "senha": senha}
    return cliente.post("/api/v1/contas/nova-senha", json=corpo).status_code


@pytest.fixture
def marina(pronto: Database[Documento]) -> ObjectId:
    pronto["usuarios"].update_one(
        {"nome_usuario": "marina"}, {"$set": {"email": "marina@example.com"}}
    )
    return pronto["usuarios"].find_one({"nome_usuario": "marina"})["_id"]


def test_sem_as_chaves_so_o_login_funciona(cliente: TestClient) -> None:
    assert cliente.get("/api/v1/contas/opcoes").json() == {
        "recaptcha_chave": None,
        "google_cliente_id": None,
        "cadastro": False,
        "recuperacao": False,
    }
    assert cliente.post("/api/v1/contas", json=CONTA).status_code == 503
    assert pedir(cliente) == 503
    assert entrar(cliente, "marina") == 200


def test_opcoes_com_as_chaves(cliente: TestClient, correio: CorreioFalso) -> None:
    assert cliente.get("/api/v1/contas/opcoes").json() == {
        "recaptcha_chave": "chave-do-site",
        "google_cliente_id": None,
        "cadastro": True,
        "recuperacao": True,
    }


# reCAPTCHA


@pytest.mark.parametrize("resposta", [None, "", "robo"])
def test_login_exige_o_recaptcha(
    cliente: TestClient, google: GoogleFalso, pronto: Database[Documento], resposta: str | None
) -> None:
    corpo = {"nome_usuario": "marina", "senha": SENHA}

    recusado = cliente.post("/api/v1/sessao", json=corpo | {"recaptcha": resposta})

    assert recusado.status_code == 422
    assert pronto["acessos"].count_documents({}) == 0
    aceito = cliente.post("/api/v1/sessao", json=corpo | {"recaptcha": "humano"})
    assert aceito.status_code == 200


@pytest.mark.parametrize("falha", [{"status": 500}, {"chave_recusada": True}])
def test_google_fora_do_ar_nao_impede_o_login_mas_impede_o_cadastro(
    cliente: TestClient, google: GoogleFalso, falha: Documento
) -> None:
    for campo, valor in falha.items():
        setattr(google, campo, valor)
    corpo = {"nome_usuario": "marina", "senha": SENHA, "recaptcha": "humano"}

    assert cliente.post("/api/v1/sessao", json=corpo).status_code == 200
    assert cliente.post("/api/v1/contas", json=CONTA).status_code == 503


# Cadastro


def test_conta_nova_entra_e_so_consulta(
    cliente: TestClient, google: GoogleFalso, pronto: Database[Documento]
) -> None:
    criada = cliente.post("/api/v1/contas", json=CONTA)

    assert criada.status_code == 201
    dados = criada.json()
    assert (dados["nome_usuario"], dados["email"]) == ("joana", "joana@example.com")
    assert (dados["perfil"], dados["porto_id"]) == ("CONSULTA", None)
    assert cliente.get("/api/v1/sessao").json()["nome_usuario"] == "joana"
    assert len(cliente.get("/api/v1/portos").json()) == 2
    assert cliente.get("/api/v1/portos/paranagua/painel").status_code == 200
    assert cliente.post("/api/v1/portos/paranagua/escalas").status_code == 403
    assert cliente.get("/api/v1/usuarios").status_code == 403
    assert pronto["acessos"].find_one()["evento"] == "LOGIN"


def test_administrador_libera_a_conta_nova(cliente: TestClient, google: GoogleFalso) -> None:
    joana = cliente.post("/api/v1/contas", json=CONTA).json()["id"]
    app.state.recaptcha = None
    entrar(cliente, "admin")

    liberada = cliente.patch(
        f"/api/v1/usuarios/{joana}", json={"perfil": "OPERADOR", "porto_id": "paranagua"}
    )

    assert (liberada.json()["perfil"], liberada.json()["porto_id"]) == ("OPERADOR", "paranagua")


@pytest.mark.parametrize("campos", [{"nome_usuario": "MARINA"}, {"email": "MARINA@example.com"}])
def test_cadastro_repetido_nao_diz_qual_campo(
    cliente: TestClient, google: GoogleFalso, marina: ObjectId, campos: Documento
) -> None:
    resposta = cliente.post("/api/v1/contas", json=CONTA | campos)

    assert resposta.status_code == 409
    assert resposta.json()["detail"] == "Este nome de usuário ou e-mail já está em uso."


@pytest.mark.parametrize(
    "campos",
    [
        {"recaptcha": "robo"},
        {"email": "sem-arroba"},
        {"senha": "curta"},
        {"nome_usuario": "com espaço"},
        {"perfil": "ADMINISTRADOR"},
        {"porto_id": "paranagua"},
    ],
)
def test_cadastro_invalido_e_recusado(
    cliente: TestClient, google: GoogleFalso, pronto: Database[Documento], campos: Documento
) -> None:
    assert cliente.post("/api/v1/contas", json=CONTA | campos).status_code == 422
    assert pronto["usuarios"].count_documents({}) == 2


# Recuperação de senha


def test_troca_a_senha_pelo_link(
    cliente: TestClient, correio: CorreioFalso, marina: ObjectId, pronto: Database[Documento]
) -> None:
    segredo = app.state.config.jwt_segredo.get_secret_value()
    sessao_antiga = criar_token(marina, segredo, datetime.now(UTC) - timedelta(minutes=1))

    assert pedir(cliente, "Marina@Example.com") == 202
    destinatario, texto = correio.enviados[0]
    assert destinatario == "marina@example.com"
    assert "Seu nome de usuário é marina" in texto
    codigo = codigo_de(correio)
    assert codigo not in str(pronto["recuperacoes"].find_one())

    assert trocar(cliente, codigo) == 200
    assert cliente.get("/api/v1/sessao").json()["nome_usuario"] == "marina"
    assert trocar(cliente, codigo) == 422
    cliente.cookies.clear()
    antiga = cliente.get("/api/v1/sessao", headers={"cookie": f"sessao={sessao_antiga}"})
    assert antiga.status_code == 401
    app.state.recaptcha = None
    assert entrar(cliente, "marina") == 401
    assert entrar(cliente, "marina", "senha-nova-123") == 200


@pytest.mark.parametrize(
    ("idioma", "assunto", "saudacao"),
    [
        ("pt-BR", "Troca de senha do HarborFlow", "Olá, marina."),
        ("en", "HarborFlow password change", "Hello, marina."),
        ("es", "Cambio de contraseña de HarborFlow", "Hola, marina."),
        ("zh-CN", "HarborFlow 密码更改", "您好，marina。"),  # noqa: RUF001
        ("ar", "تغيير كلمة مرور HarborFlow", "مرحباً marina،"),
    ],
)
def test_email_sai_no_idioma_da_tela(
    cliente: TestClient,
    correio: CorreioFalso,
    marina: ObjectId,
    idioma: str,
    assunto: str,
    saudacao: str,
) -> None:
    cliente.headers["Accept-Language"] = idioma
    assert pedir(cliente) == 202

    assert correio.assuntos == [assunto]
    assert correio.enviados[0][1].startswith(saudacao)
    assert trocar(cliente, codigo_de(correio)) == 200


def test_trocar_a_senha_libera_quem_errou_demais(
    cliente: TestClient, correio: CorreioFalso, marina: ObjectId
) -> None:
    pedir(cliente)
    app.state.recaptcha = None
    assert [entrar(cliente, "marina", "errada") for _ in range(6)][-1] == 429

    assert trocar(cliente, codigo_de(correio)) == 200

    assert entrar(cliente, "marina", "senha-nova-123") == 200


def test_email_sem_conta_ou_desativado_tem_a_mesma_resposta(
    cliente: TestClient, correio: CorreioFalso, marina: ObjectId, pronto: Database[Documento]
) -> None:
    pronto["usuarios"].update_one({"_id": marina}, {"$set": {"ativo": False}})

    assert pedir(cliente) == pedir(cliente, "ninguem@example.com") == 202
    assert correio.enviados == []


def test_no_maximo_tres_emails_por_hora(
    cliente: TestClient, correio: CorreioFalso, marina: ObjectId
) -> None:
    with ThreadPoolExecutor(8) as executor:
        status = set(executor.map(lambda _: pedir(cliente), range(8)))

    assert status == {202}
    assert len(correio.enviados) <= 3


def test_falha_no_envio_nao_gasta_o_limite(
    cliente: TestClient, correio: CorreioFalso, marina: ObjectId
) -> None:
    correio.fora_do_ar = True
    assert [pedir(cliente) for _ in range(4)] == [202] * 4

    correio.fora_do_ar = False
    assert pedir(cliente) == 202
    assert len(correio.enviados) == 1


@pytest.mark.parametrize(
    "mudanca",
    [
        {"ativo": False},
        {"email": "outra@example.com"},
        {"senha_definida_em": datetime.now(UTC) + timedelta(minutes=1)},
    ],
)
def test_link_perde_a_validade_se_a_conta_mudar(
    cliente: TestClient,
    correio: CorreioFalso,
    marina: ObjectId,
    pronto: Database[Documento],
    mudanca: Documento,
) -> None:
    pedir(cliente)
    pronto["usuarios"].update_one({"_id": marina}, {"$set": mudanca})

    assert trocar(cliente, codigo_de(correio)) == 422


def test_link_vale_por_uma_hora(
    cliente: TestClient, correio: CorreioFalso, marina: ObjectId, pronto: Database[Documento]
) -> None:
    pedir(cliente)
    pronto["recuperacoes"].update_one(
        {}, {"$set": {"criada_em": datetime.now(UTC) - timedelta(minutes=61)}}
    )

    assert trocar(cliente, codigo_de(correio)) == 422
    assert trocar(cliente, "inventado") == 422


def test_senha_curta_nao_gasta_o_link(
    cliente: TestClient, correio: CorreioFalso, marina: ObjectId
) -> None:
    pedir(cliente)

    assert trocar(cliente, codigo_de(correio), "curta") == 422
    assert trocar(cliente, codigo_de(correio)) == 200


# E-mail no cadastro feito pelo administrador


def test_administrador_informa_o_email(admin: TestClient, marina: ObjectId) -> None:
    novo = {"nome_usuario": "paulo", "senha": "cais-do-porto", "porto_id": "paranagua"}

    repetido = admin.post("/api/v1/usuarios", json=novo | {"email": "marina@example.com"})
    assert repetido.status_code == 409
    assert "e-mail" in repetido.json()["detail"]

    paulo = admin.post("/api/v1/usuarios", json=novo).json()
    assert paulo["email"] is None
    url = f"/api/v1/usuarios/{paulo['id']}"
    assert admin.patch(url, json={"email": "marina@example.com"}).status_code == 409
    assert admin.patch(url, json={"email": "Paulo@example.com"}).json()["email"] == (
        "paulo@example.com"
    )
    assert admin.patch(url, json={}).json()["email"] == "paulo@example.com"


# Envio por SMTP


def test_smtp_com_senha_recusada_vira_falha_no_envio(monkeypatch: pytest.MonkeyPatch) -> None:
    class ServidorFalso:
        fechado = False

        def __init__(self, *_: object, **__: object) -> None:
            pass

        def login(self, *_: str) -> None:
            raise smtplib.SMTPAuthenticationError(535, b"recusado")

        def close(self) -> None:
            ServidorFalso.fechado = True

    monkeypatch.setattr(smtplib, "SMTP_SSL", ServidorFalso)
    correio = Correio("smtp.example.com", 465, "a@example.com", "a@example.com", "errada")

    with pytest.raises(FalhaNoEnvio, match="SMTPAuthenticationError"):
        correio.enviar("b@example.com", "Oi", "Texto")
    assert ServidorFalso.fechado


def test_email_em_arabe_vai_tambem_da_direita_para_a_esquerda(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    enviadas: list[EmailMessage] = []

    class ServidorFalso:
        def __init__(self, *_: object, **__: object) -> None:
            pass

        def __enter__(self) -> "ServidorFalso":
            return self

        def __exit__(self, *_: object) -> None:
            pass

        def login(self, *_: str) -> None:
            pass

        def send_message(self, mensagem: EmailMessage) -> None:
            enviadas.append(mensagem)

    monkeypatch.setattr(smtplib, "SMTP_SSL", ServidorFalso)
    correio = Correio("smtp.example.com", 465, "a@example.com", "a@example.com", "senha")

    correio.enviar("b@example.com", "Oi", "Olá, <b>.\n\nhttps://exemplo.com/#x\n", da_direita=True)
    correio.enviar("b@example.com", "Oi", "Texto")

    html = enviadas[0].get_body(("html",))
    assert html is not None
    assert html.get_content().strip() == (
        '<div dir="rtl"><p>Olá, &lt;b&gt;.</p>'
        '<p><a href="https://exemplo.com/#x" dir="ltr">https://exemplo.com/#x</a></p></div>'
    )
    assert enviadas[1].get_body(("html",)) is None


@pytest.mark.parametrize(
    ("variaveis", "ligado"),
    [
        ({}, False),
        ({"SMTP_REMETENTE": "a@example.com"}, True),
        ({"SMTP_USUARIO": "a@example.com"}, False),
        ({"SMTP_USUARIO": "a@example.com", "SMTP_SENHA": "segredo"}, True),
    ],
)
def test_email_so_liga_com_a_configuracao_completa(
    monkeypatch: pytest.MonkeyPatch, variaveis: dict[str, str], ligado: bool
) -> None:
    for nome in ("SMTP_USUARIO", "SMTP_SENHA", "SMTP_REMETENTE"):
        monkeypatch.delenv(nome, raising=False)
    monkeypatch.setenv("SMTP_SERVIDOR", "smtp.example.com")
    for nome, valor in variaveis.items():
        monkeypatch.setenv(nome, valor)

    assert (criar_correio(Config(_env_file=None)) is not None) is ligado
