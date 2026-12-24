"""Cria a conta da demonstração, que abre sem senha pelo botão da tela de login.

uv run python -m scripts.criar_visitante
"""

import secrets
import sys
from datetime import UTC, datetime

from app.banco import criar_cliente
from app.colecoes import preparar_banco
from app.config import Config
from app.dominio.usuario import Perfil
from app.repositorios.portos import RepositorioDePortos
from app.repositorios.usuarios import RepositorioDeUsuarios
from app.servicos.erros import ErroDeNegocio
from app.servicos.usuarios import ServicoDeUsuarios

NOME = "visitante"


def main() -> None:
    config = Config()
    with criar_cliente(config) as cliente:
        banco = cliente[config.mongodb_banco]
        preparar_banco(banco)
        servico = ServicoDeUsuarios(RepositorioDeUsuarios(banco), RepositorioDePortos(banco))
        # Ninguém usa esta senha: a demonstração abre sem ela
        senha = secrets.token_urlsafe(32)
        try:
            servico.criar(NOME, senha, Perfil.VISITANTE, None, datetime.now(UTC))
        except ErroDeNegocio as erro:
            sys.exit(str(erro))
    print("Demonstração liberada. Para desligar, desative o usuário visitante em Administração.")


if __name__ == "__main__":
    main()
