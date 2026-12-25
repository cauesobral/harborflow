"""API para os testes do site no navegador: banco próprio e serviços externos falsos.

uv run python -m tests.servidor_do_navegador
"""

import os
from datetime import UTC, datetime
from pathlib import Path

import httpx2
import uvicorn

from app import main as api
from app.banco import criar_cliente
from app.config import Config
from app.dominio.usuario import Perfil
from app.integracoes.google import IdentidadeDoGoogle
from app.repositorios.portos import RepositorioDePortos
from app.repositorios.usuarios import RepositorioDeUsuarios
from app.servicos.usuarios import ServicoDeUsuarios
from scripts.importar_json import importar
from tests.conftest import CorreioFalso, FilaFalsa, GoogleFalso, OpenMeteoFalsa
from tests.frota_de_exemplo import incluir_bercos, incluir_frota

BANCO = "harborflow_navegador"
DESKTOP = Path(__file__).parents[2] / "desktop"
SENHA_DO_ADMIN = "senha-so-dos-testes"


class BotaoDoGoogleFalso:
    """Aceita o próprio e-mail como credencial, no lugar do token assinado pelo Google."""

    cliente_id = "cliente-de-teste"

    def identificar(self, credencial: str) -> IdentidadeDoGoogle:
        return IdentidadeDoGoogle(id=credencial, email=credencial)


def main() -> None:
    os.environ["MONGODB_BANCO"] = BANCO
    os.environ["RECAPTCHA_CHAVE_DO_SITE"] = "chave-do-site"
    os.environ["RECAPTCHA_CHAVE_SECRETA"] = "chave-secreta"
    os.environ["GOOGLE_CLIENTE_ID"] = "cliente-de-teste"
    os.environ["VERCEL"] = "1"  # sem consumidor ligado, a própria API gera os relatórios
    agora = datetime.now(UTC)
    with criar_cliente(Config()) as cliente:
        cliente.drop_database(BANCO)
        banco = cliente[BANCO]
        importar(banco, DESKTOP)
        # Poucos berços, para que os testes saibam qual será sugerido
        banco["bercos"].delete_many({})
        incluir_bercos(banco, DESKTOP)
        incluir_frota(banco, DESKTOP, agora)
        usuarios = ServicoDeUsuarios(RepositorioDeUsuarios(banco), RepositorioDePortos(banco))
        usuarios.criar(
            "admin", SENHA_DO_ADMIN, Perfil.ADMINISTRADOR, None, agora, email="admin@example.com"
        )
        usuarios.criar("visitante", SENHA_DO_ADMIN, Perfil.VISITANTE, None, agora)

    open_meteo = OpenMeteoFalsa()
    open_meteo.vento_ms, open_meteo.mare_m = 4.2, 0.33
    google = GoogleFalso()

    def responder(pedido: httpx2.Request) -> httpx2.Response:
        servico = google if pedido.url.host == "www.google.com" else open_meteo
        return servico.responder(pedido)

    api.criar_cliente_http = lambda: httpx2.Client(transport=httpx2.MockTransport(responder))
    api.criar_listas = lambda _: {}
    api.criar_google = lambda _: BotaoDoGoogleFalso()
    api.criar_fila = lambda _: FilaFalsa()
    correio = CorreioFalso()
    api.criar_correio = lambda _: correio

    @api.app.get("/api/v1/teste/emails/{destinatario}")
    def ultimo_email(destinatario: str) -> str:
        """Só existe aqui: faz o papel da caixa de entrada de quem se cadastra."""
        return next(texto for para, texto in reversed(correio.enviados) if para == destinatario)

    uvicorn.run(api.app, port=8001, log_level="warning")


if __name__ == "__main__":
    main()
