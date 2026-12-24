import pytest
from fastapi.testclient import TestClient

from app.main import app


def test_saude_com_banco_no_ar() -> None:
    with TestClient(app) as cliente:
        resposta = cliente.get("/api/v1/saude")

    assert resposta.status_code == 200
    assert resposta.json() == {"api": "ok", "banco": "ok"}


def test_saude_com_banco_fora_do_ar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MONGODB_URI", "mongodb://127.0.0.1:1")
    monkeypatch.setenv("MONGODB_TIMEOUT_MS", "200")

    with TestClient(app) as cliente:
        resposta = cliente.get("/api/v1/saude")

    assert resposta.status_code == 503
    assert resposta.json() == {"api": "ok", "banco": "indisponivel"}
