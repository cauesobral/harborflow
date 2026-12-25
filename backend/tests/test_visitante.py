from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo.database import Database

from app.banco import Documento
from app.main import app
from scripts import criar_visitante
from tests.conftest import entrar

# Exceções, conferidas em test_relatorios.py e test_importacao.py. A importação só traz o que o
# próprio porto publica
EXCECOES = ("/relatorios", "/importacao")
PUBLICAS = ("/api/v1/sessao", "/api/v1/contas")  # não dependem de quem está conectado


def test_visitante_ve_todos_os_portos(visitante: TestClient) -> None:
    portos = [porto["id"] for porto in visitante.get("/api/v1/portos").json()]

    assert len(portos) == 2
    for porto in portos:
        for tela in ("painel", "fila", "escalas", "historico", "bercos"):
            assert visitante.get(f"/api/v1/portos/{porto}/{tela}").status_code == 200


def test_visitante_nao_altera_nada(visitante: TestClient) -> None:
    """Percorre o OpenAPI, para que uma rota nova também seja conferida."""
    rotas = [
        (metodo.upper(), rota)
        for rota, metodos in app.openapi()["paths"].items()
        for metodo in metodos
        if metodo != "get"
        and not rota.startswith(PUBLICAS)
        and not any(excecao in rota for excecao in EXCECOES)
    ]
    assert len(rotas) >= 10

    for metodo, rota in rotas:
        url = rota.format(
            porto_id="santos",
            escala_id=ObjectId(),
            berco_id=ObjectId(),
            usuario_id=ObjectId(),
            relatorio_id=ObjectId(),
            evento="CHEGADA",
        )
        assert visitante.request(metodo, url, json={}).status_code == 403, (metodo, rota)


def test_visitante_nao_ve_usuarios_nem_acessos(visitante: TestClient) -> None:
    assert visitante.get("/api/v1/usuarios").status_code == 403
    assert visitante.get("/api/v1/acessos").status_code == 403


def test_visita_nao_e_registrada(visitante: TestClient, pronto: Database[Documento]) -> None:
    assert visitante.delete("/api/v1/sessao").status_code == 204
    assert visitante.get("/api/v1/sessao").status_code == 401
    assert pronto["acessos"].count_documents({}) == 0


def test_sem_conta_ativa_a_demonstracao_fica_fechada(
    visitante: TestClient, pronto: Database[Documento]
) -> None:
    pronto["usuarios"].update_one({"nome_usuario": "visitante"}, {"$set": {"ativo": False}})

    assert visitante.get("/api/v1/sessao").status_code == 401
    assert visitante.post("/api/v1/sessao/visitante").status_code == 404


def test_perfil_de_visitante_nao_e_trocado(
    visitante: TestClient, pronto: Database[Documento]
) -> None:
    """Uma sessão aberta sem senha não pode virar sessão de administrador."""
    ids = {u["nome_usuario"]: u["_id"] for u in pronto["usuarios"].find()}
    entrar(visitante, "admin")

    for nome, perfil in [("visitante", "ADMINISTRADOR"), ("marina", "VISITANTE")]:
        resposta = visitante.patch(f"/api/v1/usuarios/{ids[nome]}", json={"perfil": perfil})
        assert resposta.status_code == 409
    url = f"/api/v1/usuarios/{ids['visitante']}"
    assert visitante.patch(url, json={"ativo": False}).json()["ativo"] is False


def test_script_libera_a_demonstracao(cliente: TestClient) -> None:
    assert cliente.post("/api/v1/sessao/visitante").status_code == 404

    criar_visitante.main()

    assert cliente.post("/api/v1/sessao/visitante").json()["perfil"] == "VISITANTE"
