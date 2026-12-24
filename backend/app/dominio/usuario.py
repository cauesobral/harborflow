from enum import StrEnum


class Perfil(StrEnum):
    ADMINISTRADOR = "ADMINISTRADOR"
    OPERADOR = "OPERADOR"
    # Os dois abaixo veem todos os portos, sem alterar nada
    CONSULTA = "CONSULTA"  # quem se cadastrou pelo site e ainda não foi liberado para operar
    VISITANTE = "VISITANTE"  # a demonstração, que abre sem senha


PERFIS_DE_CONSULTA = frozenset({Perfil.CONSULTA, Perfil.VISITANTE})


class EventoDeAcesso(StrEnum):
    LOGIN = "LOGIN"
    FALHA = "FALHA"
    SAIDA = "SAIDA"


def normalizar_nome(nome: str) -> str:
    """O nome de usuário não diferencia maiúsculas."""
    return nome.strip().casefold()


def normalizar_email(email: str) -> str:
    return email.strip().lower()
