"""Situação das partes do sistema, para a página de status e as métricas."""

from collections.abc import Mapping
from enum import StrEnum


class Componente(StrEnum):
    BANCO = "BANCO"
    PREVISAO = "PREVISAO"
    NAVIOS_ANUNCIADOS = "NAVIOS_ANUNCIADOS"
    RELATORIOS = "RELATORIOS"


class Estado(StrEnum):
    OPERANDO = "OPERANDO"
    INSTAVEL = "INSTAVEL"  # funciona com dados antigos ou pela metade
    FORA_DO_AR = "FORA_DO_AR"
    DESLIGADO = "DESLIGADO"  # não foi configurado neste ambiente
    NAO_VERIFICADO = "NAO_VERIFICADO"


# Sem o banco nada funciona; sem os outros, o porto continua operando
ESSENCIAIS = frozenset({Componente.BANCO})
PROBLEMAS = frozenset({Estado.INSTAVEL, Estado.FORA_DO_AR})


def estado_geral(estados: Mapping[Componente, Estado]) -> Estado:
    if any(estados[componente] == Estado.FORA_DO_AR for componente in ESSENCIAIS):
        return Estado.FORA_DO_AR
    if PROBLEMAS.intersection(estados.values()):
        return Estado.INSTAVEL
    return Estado.OPERANDO
