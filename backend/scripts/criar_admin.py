"""Cria um administrador. É assim que nasce o primeiro usuário da API.

uv run python -m scripts.criar_admin admin
"""

import argparse
import sys
from datetime import UTC, datetime
from getpass import getpass

from pydantic import ValidationError

from app.banco import criar_cliente
from app.colecoes import preparar_banco
from app.config import Config
from app.dominio.usuario import Perfil
from app.esquemas.usuarios import UsuarioEntrada
from app.repositorios.portos import RepositorioDePortos
from app.repositorios.usuarios import RepositorioDeUsuarios
from app.servicos.erros import ErroDeNegocio
from app.servicos.usuarios import ServicoDeUsuarios


def main() -> None:
    parser = argparse.ArgumentParser(description="Cria um administrador.")
    parser.add_argument("nome_usuario")
    nome = parser.parse_args().nome_usuario

    senha = getpass("Senha: ")
    if senha != getpass("Repita a senha: "):
        sys.exit("As senhas não conferem.")
    try:
        entrada = UsuarioEntrada(nome_usuario=nome, senha=senha, perfil=Perfil.ADMINISTRADOR)
    except ValidationError:
        sys.exit(
            "Use de 3 a 40 letras sem acento, números, ponto, hífen ou sublinhado no nome "
            "e de 8 a 128 caracteres na senha."
        )

    config = Config()
    with criar_cliente(config) as cliente:
        banco = cliente[config.mongodb_banco]
        preparar_banco(banco)
        servico = ServicoDeUsuarios(RepositorioDeUsuarios(banco), RepositorioDePortos(banco))
        try:
            usuario = servico.criar(
                entrada.nome_usuario, senha, entrada.perfil, None, datetime.now(UTC)
            )
        except ErroDeNegocio as erro:
            sys.exit(str(erro))
    print(f"Administrador {usuario['nome_usuario']} criado.")


if __name__ == "__main__":
    main()
