import os
from base64 import b64encode
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo.database import Database

from app.banco import Documento
from app.seguranca import criar_token
from tests.conftest import SENHA, entrar

CONTA = "/api/v1/conta"
JPEG = b"\xff\xd8\xff\xe0 uma foto"


def enviar_foto(cliente: TestClient, imagem: bytes = JPEG) -> Any:
    return cliente.put(f"{CONTA}/foto", json={"imagem": b64encode(imagem).decode()})


def excluir(cliente: TestClient, confirmacao: str = SENHA) -> int:
    return cliente.post(f"{CONTA}/exclusao", json={"confirmacao": confirmacao}).status_code


def marina(banco: Database[Documento]) -> Documento | None:
    return banco["usuarios"].find_one({"nome_usuario": "marina"})


@pytest.fixture
def sem_senha(operador: TestClient, pronto: Database[Documento]) -> TestClient:
    """A Marina como quem só entra com o Google."""
    pronto["usuarios"].update_one(
        {"nome_usuario": "marina"}, {"$set": {"senha_hash": None, "google_id": "1001"}}
    )
    return operador


# Dados


def test_sessao_diz_se_ha_senha_e_foto_sem_mostrar_o_hash(operador: TestClient) -> None:
    dados = operador.get("/api/v1/sessao").json()

    assert (dados["tem_senha"], dados["foto_em"]) == (True, None)
    assert "senha_hash" not in dados


def test_troca_o_nome_sem_pedir_a_senha(operador: TestClient) -> None:
    resposta = operador.patch(CONTA, json={"nome_usuario": "Marina.Reis"})

    assert (resposta.status_code, resposta.json()["nome_usuario"]) == (200, "marina.reis")
    assert entrar(operador, "marina.reis") == 200


def test_nome_de_outra_pessoa_e_recusado(operador: TestClient) -> None:
    assert operador.patch(CONTA, json={"nome_usuario": "admin"}).status_code == 409


def test_trocar_o_email_exige_a_senha(operador: TestClient, pronto: Database[Documento]) -> None:
    novo = {"email": "Marina@example.com"}
    assert operador.patch(CONTA, json=novo).status_code == 422
    assert operador.patch(CONTA, json={**novo, "senha_atual": "errada"}).status_code == 403
    assert "email" not in (marina(pronto) or {})

    resposta = operador.patch(CONTA, json={**novo, "senha_atual": SENHA})

    assert resposta.json()["email"] == "marina@example.com"
    # O mesmo e-mail não é uma troca
    assert operador.patch(CONTA, json=novo).status_code == 200


# Senha


def test_troca_a_senha_e_encerra_so_as_outras_sessoes(
    operador: TestClient, pronto: Database[Documento]
) -> None:
    # A emissão só tem segundos: uma sessão aberta agora empataria com a troca
    um_minuto_atras = datetime.now(UTC) - timedelta(minutes=1)
    segredo = os.environ["JWT_SEGREDO"]
    antiga = criar_token((marina(pronto) or {})["_id"], segredo, um_minuto_atras)
    corpo = {"senha_atual": SENHA, "senha_nova": "senha-nova-123"}

    assert operador.put(f"{CONTA}/senha", json=corpo).status_code == 200

    assert operador.get("/api/v1/sessao").status_code == 200
    operador.cookies.clear()
    operador.cookies.set("sessao", antiga)
    assert operador.get("/api/v1/sessao").status_code == 401
    assert entrar(operador, "marina", "senha-nova-123") == 200


def test_senha_errada_tem_o_limite_do_login_e_nao_encerra_a_sessao(
    operador: TestClient, pronto: Database[Documento]
) -> None:
    status = [excluir(operador, "errada") for _ in range(6)]

    assert status == [403] * 5 + [429]
    assert operador.get("/api/v1/sessao").status_code == 200
    assert marina(pronto) is not None


def test_senha_certa_nao_fica_nos_acessos(
    operador: TestClient, pronto: Database[Documento]
) -> None:
    corpo = {"email": "marina@example.com", "senha_atual": SENHA}
    operador.patch(CONTA, json=corpo)

    assert [a["evento"] for a in pronto["acessos"].find()] == ["LOGIN"]


def test_conta_sem_senha_precisa_criar_uma_antes(sem_senha: TestClient) -> None:
    corpo = {"email": "outra@example.com"}
    assert sem_senha.patch(CONTA, json=corpo).status_code == 409
    corpo = {"senha_atual": "qualquer", "senha_nova": "senha-nova-123"}
    assert sem_senha.put(f"{CONTA}/senha", json=corpo).status_code == 409


# Foto


def test_envia_ve_e_remove_a_foto(operador: TestClient, pronto: Database[Documento]) -> None:
    assert operador.get(f"{CONTA}/foto").status_code == 404

    assert enviar_foto(operador).json()["foto_em"] is not None
    foto = operador.get(f"{CONTA}/foto")
    assert (foto.content, foto.headers["content-type"]) == (JPEG, "image/jpeg")
    assert foto.headers["x-content-type-options"] == "nosniff"

    assert operador.delete(f"{CONTA}/foto").json()["foto_em"] is None
    assert pronto["fotos"].count_documents({}) == 0


@pytest.mark.parametrize("imagem", [b"<svg onload=alert(1)>", b"", JPEG + b"0" * 110_000])
def test_recusa_o_que_nao_e_uma_foto_pequena(operador: TestClient, imagem: bytes) -> None:
    assert enviar_foto(operador, imagem).status_code == 422
    assert operador.get(f"{CONTA}/foto").status_code == 404


def test_cada_um_so_ve_a_propria_foto(operador: TestClient) -> None:
    enviar_foto(operador)
    assert entrar(operador, "admin") == 200

    assert operador.get(f"{CONTA}/foto").status_code == 404


# Exclusão


def test_exclui_a_conta_e_o_que_e_so_dela(
    operador: TestClient, pronto: Database[Documento]
) -> None:
    agora = datetime.now(UTC)
    enviar_foto(operador)
    relatorio = {
        "porto_id": "santos",
        "porto_nome": "Porto de Santos",
        "de": "2026-12-01",
        "ate": "2026-12-02",
        "situacao": "NA_FILA",
        "pedido_em": agora,
        "tentativas": 0,
        "visto": False,
    }
    usuario_id = (marina(pronto) or {})["_id"]
    outro_id = ObjectId()
    for dono in (usuario_id, outro_id):
        pronto["relatorios"].insert_one({**relatorio, "usuario_id": dono})
    pronto["recuperacoes"].insert_one(
        {"usuario_id": usuario_id, "email": "m@example.com", "token_hash": "x", "criada_em": agora}
    )

    assert excluir(operador) == 204

    assert "sessao" not in operador.cookies
    assert marina(pronto) is None
    assert pronto["fotos"].count_documents({}) == 0
    assert pronto["recuperacoes"].count_documents({}) == 0
    assert [r["usuario_id"] for r in pronto["relatorios"].find()] == [outro_id]
    assert pronto["acessos"].count_documents({"usuario_id": usuario_id}) == 1
    assert entrar(operador, "marina") == 401


def test_sessao_aberta_em_outro_aparelho_cai_com_a_exclusao(operador: TestClient) -> None:
    outra = operador.cookies["sessao"]
    excluir(operador)
    operador.cookies.set("sessao", outra)

    assert operador.get("/api/v1/sessao").status_code == 401


def test_conta_sem_senha_confirma_com_o_nome(sem_senha: TestClient) -> None:
    assert excluir(sem_senha, "admin") == 403
    assert excluir(sem_senha, "Marina") == 204


def test_o_unico_administrador_nao_pode_se_excluir(
    admin: TestClient, pronto: Database[Documento]
) -> None:
    assert excluir(admin) == 409

    # Um administrador desativado não conta
    pronto["usuarios"].update_one(
        {"nome_usuario": "marina"}, {"$set": {"perfil": "ADMINISTRADOR", "ativo": False}}
    )
    assert excluir(admin) == 409

    pronto["usuarios"].update_one({"nome_usuario": "marina"}, {"$set": {"ativo": True}})
    assert excluir(admin) == 204


# Demonstração


def test_visitante_nao_altera_nem_exclui_a_conta_de_todos(
    visitante: TestClient, pronto: Database[Documento]
) -> None:
    corpo = {"senha_atual": SENHA, "senha_nova": "senha-nova-123"}
    respostas = [
        visitante.patch(CONTA, json={"nome_usuario": "outro"}).status_code,
        visitante.put(f"{CONTA}/senha", json=corpo).status_code,
        enviar_foto(visitante).status_code,
        visitante.delete(f"{CONTA}/foto").status_code,
        excluir(visitante),
        excluir(visitante, "visitante"),
    ]

    assert set(respostas) == {403}
    assert pronto["usuarios"].count_documents({"nome_usuario": "visitante"}) == 1


def test_exige_login(cliente: TestClient) -> None:
    assert excluir(cliente) == 401
    assert cliente.get(f"{CONTA}/foto").status_code == 401
