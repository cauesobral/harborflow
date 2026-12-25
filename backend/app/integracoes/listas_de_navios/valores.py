"""Conversão dos textos das páginas. Lança `ValueError` no que não serve."""

import re
from datetime import UTC, datetime
from unicodedata import normalize
from zoneinfo import ZoneInfo

BRASILIA = ZoneInfo("America/Sao_Paulo")


def ler_data(texto: str) -> datetime:
    return datetime.strptime(texto, "%d/%m/%Y %H:%M").replace(tzinfo=BRASILIA).astimezone(UTC)


def ler_data_se_houver(texto: str | None) -> datetime | None:
    return ler_data(texto) if texto else None


def sem_acentos(texto: str) -> str:
    return normalize("NFKD", texto).encode("ascii", "ignore").decode().upper()


def ler_decimal(texto: str) -> float:
    return float(texto.replace(".", "").replace(",", "."))


def exigir_positivo(valor: float) -> float:
    if valor <= 0:
        raise ValueError("medida não informada")
    return valor


def exigir_preenchido(texto: str) -> str:
    if not texto:
        raise ValueError("número da viagem não informado")
    return texto


def descricao(mercadoria: str) -> str:
    """As páginas usam só maiúsculas. Siglas, como GLP e MAP, ficam como estão."""
    return mercadoria if len(mercadoria) <= 3 else mercadoria.capitalize()


def ler_nome(texto: str) -> str:
    """Tira o que vem depois do nome, como em "TARUCA (REB)" e em "MALAMIR", já programado."""
    return exigir_preenchido(re.split(r" \(REB|\n", texto)[0].strip())
