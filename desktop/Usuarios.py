"""Cadastro de usuários e verificação de senha.

O usuarios.json guarda apenas o hash (scrypt, com salt por usuário) e fica fora
do Git. Uso pela linha de comando:

    python Usuarios.py demo                          # cria usuários de demonstração
    python Usuarios.py definir <nome> [--porto ...]  # cria usuário ou troca a senha
"""
from __future__ import annotations

import argparse
import base64
import binascii
import getpass
import hashlib
import hmac
import json
import os
import secrets
import sys

USUARIOS_PATH: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "usuarios.json")
PORTOS: list[str] = ["Porto de Santos", "Porto do Rio de Janeiro",
                     "Porto de Paranaguá", "Porto de Suape"]
SENHA_MIN: int = 8
SENHA_MAX: int = 150

# Custo do scrypt: 128 * N * r = 16 MiB por verificação
_N: int = 2 ** 14
_R: int = 8
_P: int = 5

_USUARIOS_DEMO: list[tuple[str, str]] = [
    ("admin",    "Porto de Santos"),
    ("operador", "Porto de Santos"),
    ("carlos",   "Porto do Rio de Janeiro"),
    ("renata",   "Porto do Rio de Janeiro"),
    ("marina",   "Porto de Paranaguá"),
    ("jose",     "Porto de Paranaguá"),
    ("paulo",    "Porto de Suape"),
    ("lucia",    "Porto de Suape"),
]


def gerar_hash(senha: str) -> str:
    salt = secrets.token_bytes(16)
    chave = hashlib.scrypt(senha.encode("utf-8"), salt=salt, n=_N, r=_R, p=_P)
    return "$".join(["scrypt", str(_N), str(_R), str(_P),
                     base64.b64encode(salt).decode("ascii"),
                     base64.b64encode(chave).decode("ascii")])


def verificar_senha(senha: str, senha_hash: str) -> bool:
    """Compara em tempo constante; hash ausente ou malformado nunca autentica."""
    try:
        algoritmo, n, r, p, salt, esperado = senha_hash.split("$")
        if algoritmo != "scrypt":
            return False
        chave_esperada = base64.b64decode(esperado, validate=True)
        chave = hashlib.scrypt(senha.encode("utf-8"),
                               salt=base64.b64decode(salt, validate=True),
                               n=int(n), r=int(r), p=int(p))
    except (ValueError, binascii.Error):
        return False
    return hmac.compare_digest(chave, chave_esperada)


# Verificado quando o usuário não existe, para o tempo de resposta ser o mesmo
_HASH_FICTICIO: str = gerar_hash(secrets.token_urlsafe(16))


def carregar_usuarios(caminho: str | None = None) -> list[dict[str, str]]:
    """Retorna a lista de dicts {nome, porto, senha_hash}, vazia se não houver cadastro."""
    try:
        with open(caminho or USUARIOS_PATH, "r", encoding="utf-8") as f:
            dados = json.load(f)
    except (FileNotFoundError, ValueError):
        return []
    return dados if isinstance(dados, list) else []


def salvar_usuarios(usuarios: list[dict[str, str]], caminho: str | None = None) -> None:
    with open(caminho or USUARIOS_PATH, "w", encoding="utf-8") as f:
        json.dump(usuarios, f, ensure_ascii=False, indent=2)


def _buscar(usuarios: list[dict[str, str]], nome: str) -> dict[str, str] | None:
    return next((u for u in usuarios if u.get("nome", "").lower() == nome.lower()), None)


def autenticar(nome: str, senha: str, usuarios: list[dict[str, str]]) -> dict[str, str] | None:
    usuario = _buscar(usuarios, nome)
    senha_hash = usuario.get("senha_hash", "") if usuario else _HASH_FICTICIO
    return usuario if verificar_senha(senha, senha_hash) else None


def definir_senha(usuarios: list[dict[str, str]], nome: str, senha: str,
                  porto: str | None = None) -> None:
    """Cria o usuário ou atualiza a senha (e o porto, se informado)."""
    if not SENHA_MIN <= len(senha) <= SENHA_MAX:
        raise ValueError(f"A senha deve ter entre {SENHA_MIN} e {SENHA_MAX} caracteres.")
    if senha != senha.strip():
        raise ValueError("A senha não pode começar nem terminar com espaço.")
    usuario = _buscar(usuarios, nome)
    if usuario is None:
        if porto is None:
            raise ValueError("Informe --porto para criar um usuário novo.")
        usuario = {"nome": nome}
        usuarios.append(usuario)
    if porto is not None:
        usuario["porto"] = porto
    usuario.pop("senha", None)  # descarta senha em texto puro do formato antigo
    usuario["senha_hash"] = gerar_hash(senha)


def _criar_demo() -> None:
    if os.path.exists(USUARIOS_PATH):
        raise ValueError("usuarios.json já existe. Use 'definir' para trocar uma senha "
                         "ou apague o arquivo para recriar a demonstração.")
    usuarios: list[dict[str, str]] = []
    senhas: list[str] = []
    for nome, porto in _USUARIOS_DEMO:
        senhas.append(secrets.token_urlsafe(9))
        definir_senha(usuarios, nome, senhas[-1], porto)
    salvar_usuarios(usuarios)
    print("Usuários criados. Anote as senhas, elas não serão exibidas de novo:\n")
    for (nome, porto), senha in zip(_USUARIOS_DEMO, senhas):
        print(f"  {nome:<10} {senha:<14} {porto}")


def _definir(nome: str, porto: str | None) -> None:
    if not 3 <= len(nome) <= 150:
        raise ValueError("O nome deve ter entre 3 e 150 caracteres.")
    usuarios = carregar_usuarios()
    if os.path.exists(USUARIOS_PATH) and not usuarios:
        raise ValueError("usuarios.json está vazio ou inválido. Corrija ou apague o arquivo.")
    senha = getpass.getpass("Nova senha: ")
    if senha != getpass.getpass("Repita a senha: "):
        raise ValueError("As senhas não conferem.")
    definir_senha(usuarios, nome, senha, porto)
    salvar_usuarios(usuarios)
    print(f"Senha de '{nome}' definida.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Gerencia os usuários do HarborFlow.")
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("demo", help="cria os usuários de demonstração com senhas aleatórias")
    definir = sub.add_parser("definir", help="cria um usuário ou troca a senha")
    definir.add_argument("nome")
    definir.add_argument("--porto", choices=PORTOS)
    args = parser.parse_args()
    try:
        if args.comando == "demo":
            _criar_demo()
        else:
            _definir(args.nome.strip(), args.porto)
    except ValueError as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
