"""Navios esperados, fundeados e atracados que as autoridades portuárias publicam em HTML.

Não há API oficial. Quando uma página muda de formato, o leitor lança `ListaIndisponivel` em vez
de gravar dados trocados. Linhas sem o mínimo para uma escala, como as de embarcações de apoio, são
ignoradas. O que o porto não informa fica None: nada é estimado aqui, a não ser as unidades de
contêiner em Santos.
"""

import httpx2

from app.integracoes.listas_de_navios.base import ListaDeNavios, ListaIndisponivel
from app.integracoes.listas_de_navios.paranagua import ListaDeParanagua
from app.integracoes.listas_de_navios.santos import ListaDeSantos, berco_de_santos

__all__ = [
    "ListaDeNavios",
    "ListaDeParanagua",
    "ListaDeSantos",
    "ListaIndisponivel",
    "berco_de_santos",
    "criar_listas",
]


def criar_listas(http: httpx2.Client) -> dict[str, ListaDeNavios]:
    """Os portos com importação, os que publicam o itinerário completo dos navios."""
    return {"santos": ListaDeSantos(http), "paranagua": ListaDeParanagua(http)}
