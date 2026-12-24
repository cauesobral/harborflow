"""API para os testes do site no navegador: banco próprio e previsão falsa, sem usar a rede.

uv run python -m tests.servidor_do_navegador
"""

import os
from datetime import UTC, datetime
from pathlib import Path

import uvicorn

from app import main as api
from app.banco import criar_cliente
from app.config import Config
from app.dominio.usuario import Perfil
from app.repositorios.portos import RepositorioDePortos
from app.repositorios.usuarios import RepositorioDeUsuarios
from app.servicos.usuarios import ServicoDeUsuarios
from scripts.importar_json import importar
from tests.conftest import OpenMeteoFalsa

BANCO = "harborflow_navegador"
DESKTOP = Path(__file__).parents[2] / "desktop"
SENHA_DO_ADMIN = "senha-so-dos-testes"


def main() -> None:
    os.environ["MONGODB_BANCO"] = BANCO
    agora = datetime.now(UTC)
    with criar_cliente(Config()) as cliente:
        cliente.drop_database(BANCO)
        banco = cliente[BANCO]
        importar(banco, DESKTOP, agora)
        usuarios = ServicoDeUsuarios(RepositorioDeUsuarios(banco), RepositorioDePortos(banco))
        usuarios.criar("admin", SENHA_DO_ADMIN, Perfil.ADMINISTRADOR, None, agora)
        usuarios.criar("visitante", SENHA_DO_ADMIN, Perfil.VISITANTE, None, agora)

    open_meteo = OpenMeteoFalsa()
    open_meteo.vento_ms, open_meteo.mare_m = 4.2, 0.33
    api.criar_cliente_http = open_meteo.cliente_http
    uvicorn.run(api.app, port=8001, log_level="warning")


if __name__ == "__main__":
    main()
