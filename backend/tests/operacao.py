"""Atalhos dos testes que operam o Porto de Santos pela API."""

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi.testclient import TestClient
from httpx2 import Response

from app.banco import Documento
from app.dominio.escala import Anuente

SANTOS = "/api/v1/portos/santos"
TODAS_AS_ANUENCIAS = list(Anuente)


def ha(horas: float) -> str:
    return (datetime.now(UTC) - timedelta(hours=horas)).isoformat()


def navio(nome: str = "Aurora", tipo: str = "GRANEL_SOLIDO", **campos: Any) -> Documento:
    return {
        "navio": {"nome": nome, "comprimento_m": 200.0, "capacidade": 50000.0},
        "carga": {"tipo": tipo, "volume": 4000.0, "origem": "Santos", "destino": "Roterdã"},
        "calado_m": 12.0,
        "anuencias": TODAS_AS_ANUENCIAS,
        "chegou_em": ha(5),
        **campos,
    }


def incluir(cliente: TestClient, *args: str, **campos: Any) -> str:
    resposta = cliente.post(f"{SANTOS}/escalas", json=navio(*args, **campos))
    assert resposta.status_code == 201, resposta.text
    return resposta.json()["id"]


def registrar(cliente: TestClient, escala_id: str, evento: str, **campos: Any) -> Response:
    url = f"{SANTOS}/escalas/{escala_id}/eventos"
    return cliente.post(url, json={"evento": evento, **campos})


def atracar(cliente: TestClient, escala_id: str, berco_id: str, **campos: Any) -> int:
    """Com um motivo, porque só os testes da ordem da fila se importam com ela."""
    corpo = {"escala_id": escala_id, "berco_id": berco_id, "motivo": "Teste", **campos}
    return cliente.post(f"{SANTOS}/atracacoes", json=corpo).status_code
