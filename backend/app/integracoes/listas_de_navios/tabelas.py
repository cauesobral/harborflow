"""Leitura das tabelas de uma página HTML, com a biblioteca padrão."""

import re
from html.parser import HTMLParser

Tabela = list[list[str]]


class _LeitorDeTabelas(HTMLParser):
    """Lê as tabelas da página. Uma célula com `rowspan` é repetida nas linhas que ocupa."""

    def __init__(self) -> None:
        super().__init__()
        self.tabelas: list[Tabela] = []
        self._celula: list[str] | None = None
        self._linhas_da_celula = 1
        self._pendentes: dict[int, tuple[int, str]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self.tabelas.append([])
            self._pendentes = {}
        elif tag == "tr" and self.tabelas:
            self.tabelas[-1].append([])
        elif tag in ("td", "th") and self.tabelas and self.tabelas[-1]:
            self._repetir_pendentes()
            self._celula = []
            self._linhas_da_celula = int(dict(attrs).get("rowspan") or 1)
        elif tag == "br" and self._celula is not None:
            self._celula.append("\n")

    def handle_data(self, data: str) -> None:
        if self._celula is not None:
            self._celula.append(re.sub(r"\s+", " ", data))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._celula is not None:
            linha = self.tabelas[-1][-1]
            texto = "\n".join(parte.strip() for parte in "".join(self._celula).split("\n"))
            if self._linhas_da_celula > 1:
                self._pendentes[len(linha)] = (self._linhas_da_celula - 1, texto)
            linha.append(texto)
            self._celula = None
        elif tag == "tr" and self.tabelas and self.tabelas[-1]:
            self._repetir_pendentes()

    def _repetir_pendentes(self) -> None:
        linha = self.tabelas[-1][-1]
        while pendente := self._pendentes.get(len(linha)):
            restam, texto = pendente
            if restam > 1:
                self._pendentes[len(linha)] = (restam - 1, texto)
            else:
                del self._pendentes[len(linha)]
            linha.append(texto)


def ler_tabelas(html: str) -> list[Tabela]:
    """As tabelas com cabeçalho e ao menos uma linha."""
    leitor = _LeitorDeTabelas()
    leitor.feed(html)
    return [
        tabela
        for tabela in ([linha for linha in tabela if linha] for tabela in leitor.tabelas)
        if len(tabela) > 1
    ]
