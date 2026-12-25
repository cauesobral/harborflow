"""Ataques comuns, da lista da OWASP: cada teste tenta um e confere que ele não passa."""

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from pymongo.database import Database

from app.banco import Documento
from app.config import SEGREDO_DE_DESENVOLVIMENTO, Config
from app.main import app
from tests.conftest import SENHA, CorreioFalso, entrar
from tests.operacao import SANTOS, ha, incluir, navio

CONTA = "/api/v1/conta"
CONTRA_TUDO = {"$ne": None}


def usar(cliente: TestClient, token: str) -> int:
    """Consulta a sessão só com o token, como faria quem o copiou."""
    cliente.cookies.clear()
    return cliente.get("/api/v1/sessao", headers={"cookie": f"sessao={token}"}).status_code


# Injeção


@pytest.mark.parametrize(
    "corpo",
    [
        {"nome_usuario": CONTRA_TUDO, "senha": SENHA},
        {"nome_usuario": "admin", "senha": CONTRA_TUDO},
        {"nome_usuario": "admin", "senha": SENHA, "$where": "sleep(1000)"},
    ],
)
def test_operador_do_mongodb_nao_entra_no_login(cliente: TestClient, corpo: Documento) -> None:
    assert cliente.post("/api/v1/sessao", json=corpo).status_code == 422


def test_filtro_com_operador_do_mongodb_e_so_texto(operador: TestClient) -> None:
    incluir(operador, "Aurora")

    for valor in ('{"$ne": null}', ".*", "$navio.nome"):
        resposta = operador.get(f"{SANTOS}/historico", params={"navio": valor})
        assert (resposta.status_code, resposta.json()["total"]) == (200, 0)
    assert operador.get(f"{SANTOS}/historico", params={"navio[$ne]": "x"}).status_code == 422


# Escalada de privilégio


@pytest.mark.parametrize("campo", [{"perfil": "ADMINISTRADOR"}, {"porto_id": "paranagua"}])
def test_ninguem_muda_o_proprio_perfil(operador: TestClient, campo: Documento) -> None:
    assert operador.patch(CONTA, json=campo).status_code == 422
    conta = operador.get("/api/v1/sessao").json()
    assert (conta["perfil"], conta["porto_id"]) == ("OPERADOR", "santos")


def test_escala_de_outro_porto_nao_e_alcancada_pelo_proprio(
    cliente: TestClient, pronto: Database[Documento]
) -> None:
    entrar(cliente, "admin")
    criada = cliente.post("/api/v1/portos/paranagua/escalas", json=navio()).json()["id"]
    entrar(cliente, "marina")

    url = f"{SANTOS}/escalas/{criada}"
    assert cliente.patch(url, json={"situacao": "CANCELADA"}).status_code == 404
    evento = {"evento": "PERDA_DA_VEZ", "motivo": "Teste"}
    assert cliente.post(f"{url}/eventos", json=evento).status_code == 404
    assert pronto["escalas"].find_one()["situacao"] == "NA_FILA"


def test_toda_rota_exige_login_menos_as_publicas(cliente: TestClient) -> None:
    """Uma rota nova sem a verificação aparece aqui."""
    abertas = set()
    for caminho, metodos in app.openapi()["paths"].items():
        url = caminho.format(
            porto_id="santos",
            usuario_id="0" * 24,
            berco_id="0" * 24,
            escala_id="0" * 24,
            relatorio_id="0" * 24,
            evento="CHEGADA",
        )
        for metodo in metodos:
            cliente.cookies.clear()
            if cliente.request(metodo, url).status_code != 401:
                abertas.add(f"{metodo.upper()} {caminho.removeprefix('/api/v1')}")

    assert abertas == {
        "GET /saude",
        "GET /situacao",
        "GET /contas/opcoes",
        "POST /contas",
        "POST /contas/confirmacao",
        "POST /contas/recuperacao",
        "POST /contas/nova-senha",
        "POST /contas/nova-senha/conferencia",
        "POST /sessao",
        "POST /sessao/google",
        "POST /sessao/visitante",
    }


# Sessão e senha


def test_token_copiado_nao_vale_depois_da_saida(cliente: TestClient) -> None:
    entrar(cliente, "marina")
    copiado = cliente.cookies["sessao"]
    entrar(cliente, "marina")
    outro_aparelho = cliente.cookies["sessao"]

    cliente.cookies.clear()
    cliente.delete("/api/v1/sessao", headers={"cookie": f"sessao={copiado}"})

    assert usar(cliente, copiado) == 401
    assert usar(cliente, outro_aparelho) == 200


def test_saidas_antigas_sao_esquecidas(cliente: TestClient, pronto: Database[Documento]) -> None:
    for _ in range(2):
        entrar(cliente, "marina")
        cliente.delete("/api/v1/sessao")
        encerradas = pronto["usuarios"].find_one({"nome_usuario": "marina"})["sessoes_encerradas"]
        assert len(encerradas) == 1
        pronto["usuarios"].update_one(
            {"nome_usuario": "marina"},
            {"$set": {"sessoes_encerradas.0.expira_em": encerradas[0]["expira_em"].replace(2020)}},
        )


def test_trocar_de_nome_nao_zera_as_tentativas_de_senha(operador: TestClient) -> None:
    def errar() -> int:
        corpo = {"senha_atual": "errada", "senha_nova": "senha-nova-123"}
        return operador.put(f"{CONTA}/senha", json=corpo).status_code

    assert [errar() for _ in range(5)] == [403] * 5
    assert operador.patch(CONTA, json={"nome_usuario": "outra"}).status_code == 200

    assert errar() == 429


def test_uma_senha_testada_em_muitas_contas_e_barrada(cliente: TestClient) -> None:
    status = [entrar(cliente, f"usuario{i}", "123456789") for i in range(31)]

    assert status == [401] * 30 + [429]


def test_recuperar_a_conta_tira_o_google_de_quem_a_tinha(
    cliente: TestClient, correio: CorreioFalso, pronto: Database[Documento]
) -> None:
    """Quem cadastrou o e-mail de outra pessoa não pode continuar entrando na conta dela."""
    pronto["usuarios"].update_one(
        {"nome_usuario": "marina"}, {"$set": {"email": "vitima@example.com", "google_id": "666"}}
    )
    corpo: dict[str, Any] = {"email": "vitima@example.com", "recaptcha": "humano"}
    cliente.post("/api/v1/contas/recuperacao", json=corpo)
    codigo = correio.enviados[0][1].split("nova-senha#")[1].split()[0]

    corpo = {"token": codigo, "senha": "senha-nova-123"}
    assert cliente.post("/api/v1/contas/nova-senha", json=corpo).status_code == 200

    assert pronto["usuarios"].find_one({"nome_usuario": "marina"})["google_id"] is None


def test_formulario_de_outro_site_nao_abre_sessao(cliente: TestClient) -> None:
    """Um <form> só envia `text/plain` e os formatos de formulário, nunca JSON."""
    corpo = json.dumps({"nome_usuario": "marina", "senha": SENHA})

    resposta = cliente.post("/api/v1/sessao", content=corpo, headers={"content-type": "text/plain"})

    assert resposta.status_code == 422


def test_segredo_publico_nao_vale_em_producao(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SEGREDO", SEGREDO_DE_DESENVOLVIMENTO)
    monkeypatch.delenv("VERCEL", raising=False)
    Config(_env_file=None)

    monkeypatch.setenv("VERCEL", "1")
    with pytest.raises(ValidationError, match="JWT_SEGREDO"):
        Config(_env_file=None)


# Cabeçalhos


@pytest.mark.parametrize("url", ["/api/v1/saude", "/api/v1/sessao", "/api/v1/nao-existe"])
def test_respostas_levam_os_cabecalhos_de_seguranca(cliente: TestClient, url: str) -> None:
    cabecalhos = cliente.get(url).headers

    assert cabecalhos["cache-control"] == "no-store"
    assert cabecalhos["x-content-type-options"] == "nosniff"
    assert "default-src 'none'" in cabecalhos["content-security-policy"]


# Valores que derrubariam o porto inteiro


@pytest.mark.parametrize(
    "campos",
    [
        {"carga": {"tipo": "GRANEL_SOLIDO", "volume": 1e300}},
        {"chegou_em": "0001-01-01T00:00:00+14:00"},
        {"chegou_em": None, "chegada_prevista": "9999-12-31T23:00:00Z"},
    ],
)
def test_navio_com_valor_absurdo_e_recusado(operador: TestClient, campos: Documento) -> None:
    assert operador.post(f"{SANTOS}/escalas", json=navio(**campos)).status_code == 422


def test_os_maiores_valores_aceitos_nao_derrubam_as_telas(
    admin: TestClient, bercos: list[str]
) -> None:
    limite = {"pranchas_minimas": {"GRANEL_SOLIDO": 1}}
    assert admin.patch(f"{SANTOS}/bercos/{bercos[0]}", json=limite).status_code == 200
    carga = {"tipo": "GRANEL_SOLIDO", "volume": 1_000_000}
    escala = incluir(admin, "Primeiro", carga=carga)
    corpo = {"escala_id": escala, "berco_id": bercos[0], "ocorrido_em": ha(3), "motivo": "Teste"}
    assert admin.post(f"{SANTOS}/atracacoes", json=corpo).status_code == 201
    inicio = {"evento": "INICIO_DA_OPERACAO", "ocorrido_em": ha(2)}
    assert admin.post(f"{SANTOS}/escalas/{escala}/eventos", json=inicio).status_code == 200
    incluir(admin, "Segundo", carga=carga, chegou_em=None, chegada_prevista="2100-12-31T23:00:00Z")

    for tela in ("painel", "plano", "alertas", "fila", "bercos", "historico"):
        assert admin.get(f"{SANTOS}/{tela}").status_code == 200, tela


@pytest.mark.parametrize(
    "filtro", [{"de": "0001-01-01T00:00:00+14:00"}, {"ate": "9999-12-31T23:59:00-12:00"}]
)
def test_filtro_com_data_absurda_e_recusado(operador: TestClient, filtro: dict[str, str]) -> None:
    assert operador.get(f"{SANTOS}/historico", params=filtro).status_code == 422


# N+1


@pytest.mark.parametrize("tela", ["painel", "plano", "alertas", "fila", "bercos", "historico"])
def test_mais_navios_nao_aumentam_as_consultas(
    operador: TestClient, pronto: Database[Documento], bercos: list[str], tela: str
) -> None:
    def consultas() -> int:
        """Quantos comandos o MongoDB recebeu para montar a tela, contados por ele mesmo."""
        pronto["system.profile"].drop()
        pronto.command("profile", 2)
        assert operador.get(f"{SANTOS}/{tela}").status_code == 200
        pronto.command("profile", 0)
        return pronto["system.profile"].count_documents({"op": {"$in": ["query", "command"]}})

    incluir(operador, "Primeiro")
    consultas()  # a primeira também busca a previsão
    com_um = consultas()
    for i in range(10):
        incluir(operador, f"Navio {i}")

    assert consultas() == com_um > 0
