from enum import StrEnum


class Perfil(StrEnum):
    ADMINISTRADOR = "ADMINISTRADOR"
    OPERADOR = "OPERADOR"
    VISITANTE = "VISITANTE"  # vê todos os portos, sem alterar nada


class EventoDeAcesso(StrEnum):
    LOGIN = "LOGIN"
    FALHA = "FALHA"
    SAIDA = "SAIDA"


def normalizar_nome(nome: str) -> str:
    """O nome de usuário não diferencia maiúsculas."""
    return nome.strip().casefold()
