"""O que a leitura de todos os portos tem em comum."""

from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable
from datetime import datetime

import httpx2

from app.dominio.anuncio import Anuncio, Leitura
from app.integracoes.listas_de_navios.tabelas import Tabela, ler_tabelas

TIMEOUT_S = 30.0

# Os valores de uma linha da tabela, pelo nome da coluna
Linha = dict[str, str]


class ListaIndisponivel(Exception):
    pass


class ListaDeNavios(ABC):
    def __init__(self, http: httpx2.Client) -> None:
        self._http = http

    @abstractmethod
    def buscar(self, agora: datetime) -> Leitura:
        """Lança `ListaIndisponivel` se alguma das páginas não puder ser lida."""

    def _pagina(self, url: str) -> list[Tabela]:
        try:
            resposta = self._http.get(url, timeout=TIMEOUT_S)
            resposta.raise_for_status()
        except httpx2.HTTPStatusError as erro:
            raise ListaIndisponivel(f"HTTP {erro.response.status_code}") from erro
        except httpx2.HTTPError as erro:
            raise ListaIndisponivel(type(erro).__name__) from erro
        return ler_tabelas(resposta.text)


def ler_todas(linhas: Iterable[Linha], ler: Callable[[Linha], Anuncio | None]) -> list[Anuncio]:
    """Ignora as linhas sem carga e as que têm uma medida ou data que não serve."""
    anuncios = []
    for linha in linhas:
        try:
            anuncio = ler(linha)
        except ValueError:
            continue
        if anuncio and anuncio.lotes:
            anuncios.append(anuncio)
    return anuncios


def exigir_navios(*listas: list[Anuncio]) -> None:
    # Uma lista vazia nunca aconteceu; é mais provável que a página tenha mudado
    if not all(listas):
        raise ListaIndisponivel("nenhum navio reconhecido")
