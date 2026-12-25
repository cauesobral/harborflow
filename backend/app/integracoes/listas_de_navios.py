"""Listas de navios esperados que as autoridades portuárias publicam em páginas HTML.

Não há API oficial. Quando uma página muda de formato, o leitor lança `ListaIndisponivel` em vez
de gravar dados trocados. Linhas sem o mínimo para uma escala, como as de passageiros e as de
embarcações de apoio, são ignoradas.
"""

import re
from abc import ABC, abstractmethod
from collections.abc import Iterator
from datetime import UTC, datetime
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

import httpx2

from app.dominio.anuncio import Anuncio, Lote, juntar_viagens, tipo_da_mercadoria
from app.dominio.escala import TipoCarga, imo_valido

BRASILIA = ZoneInfo("America/Sao_Paulo")
TIMEOUT_S = 30.0
# Santos informa o peso dos contêineres, sempre múltiplo de 18: é o que o porto conta por unidade
TONELADAS_POR_CONTEINER = 18

Linha = dict[str, str]


class ListaIndisponivel(Exception):
    pass


class ListaDeNavios(ABC):
    url: str

    def __init__(self, http: httpx2.Client) -> None:
        self._http = http

    def buscar(self, agora: datetime) -> list[Anuncio]:
        try:
            resposta = self._http.get(self.url, timeout=TIMEOUT_S)
            resposta.raise_for_status()
        except httpx2.HTTPStatusError as erro:
            raise ListaIndisponivel(f"HTTP {erro.response.status_code}") from erro
        except httpx2.HTTPError as erro:
            raise ListaIndisponivel(type(erro).__name__) from erro
        anuncios = []
        for linha in self._linhas(resposta.text):
            try:
                anuncio = self._ler(linha, agora)
            except KeyError as erro:
                raise ListaIndisponivel(f"falta a coluna {erro}") from erro
            except ValueError:  # número ou data ausente
                continue
            if anuncio and anuncio.lotes and imo_valido(anuncio.imo):
                anuncios.append(anuncio)
        # Uma lista vazia nunca aconteceu; é mais provável que a página tenha mudado
        if not anuncios:
            raise ListaIndisponivel("nenhum navio reconhecido")
        return juntar_viagens(anuncios)

    @abstractmethod
    def _linhas(self, html: str) -> Iterator[Linha]:
        """As linhas da página, com os valores pelo nome da coluna."""

    @abstractmethod
    def _ler(self, linha: Linha, agora: datetime) -> Anuncio | None:
        """Lança `KeyError` se faltar uma coluna e `ValueError` se um valor não servir."""


class ListaDeSantos(ListaDeNavios):
    url = (
        "https://www.portodesantos.com.br/informacoes-operacionais/operacoes-portuarias/"
        "navegacao-e-movimento-de-navios/navios-esperados-carga/"
    )

    def _linhas(self, html: str) -> Iterator[Linha]:
        for _, colunas, *linhas in _tabelas(html):
            # O cabeçalho traz o nome em português e, na outra linha, em inglês
            nomes = [coluna.split("\n")[0] for coluna in colunas]
            yield from (dict(zip(nomes, linha, strict=False)) for linha in linhas)

    def _ler(self, linha: Linha, agora: datetime) -> Anuncio | None:
        dia, _, hora = linha["Cheg/Arrival"].partition(" ")
        chegada = _data(f"{dia} {hora[:5] or '00:00'}")
        # Quem passou do dia sem confirmar aparece com a data de ontem, sem hora
        if not hora and chegada.astimezone(BRASILIA).date() < agora.astimezone(BRASILIA).date():
            return None
        comprimento, calado = linha["Com/Len"].split("\n")
        # Embarque em uma linha da célula, descarga na outra
        pares = zip(linha["Mercadoria"].split("\n"), linha["Peso"].split("\n"), strict=True)
        duv = _preenchido(linha["DUV"])
        return Anuncio(
            chaves=(duv,),
            imo=linha["IMO"].removeprefix("0"),
            nome=_nome(linha["Navio"]),
            comprimento_m=_positivo(float(comprimento)),
            calado_m=_positivo(float(calado)),
            chegada_prevista=chegada,
            lotes=tuple(
                lote
                for i, (nome, peso) in enumerate(pares)
                if (lote := self._lote(nome, peso, f"{duv}/{i}"))
            ),
            bandeira=linha["Bandeira"] or None,
        )

    def _lote(self, mercadoria: str, peso: str, parcela: str) -> Lote | None:
        # O porto escreve 1 quando o peso não foi informado
        if not peso or float(peso) <= 1:
            return None
        volume = float(peso)
        tipo = tipo_da_mercadoria(mercadoria)
        if tipo == TipoCarga.CONTEINERES:
            volume = float(max(round(volume / TONELADAS_POR_CONTEINER), 1))
        return tipo and Lote(_descricao(mercadoria), tipo, volume, parcela)


class ListaDeParanagua(ListaDeNavios):
    url = "https://www.appaweb.appa.pr.gov.br/appaweb/pesquisa.aspx?WCI=relLineUpRetroativo"

    def _linhas(self, html: str) -> Iterator[Linha]:
        for titulo, colunas, *linhas in _tabelas(html):
            if titulo[0] == "ESPERADOS":
                yield from (dict(zip(colunas, linha, strict=False)) for linha in linhas)

    def _ler(self, linha: Linha, agora: datetime) -> Anuncio | None:
        mercadoria = linha["Mercadoria"]
        quantidade, _, unidade = linha["Previsto"].partition(" ")
        volume = _decimal(quantidade)
        tipo = tipo_da_mercadoria(mercadoria)
        # Contêineres vêm em movimentos, e o resto, em toneladas
        if tipo is None or volume <= 1 or (tipo == TipoCarga.CONTEINERES) != (unidade == "Movs."):
            return None
        # Nem todo navio já tem o DUV; o número da programação, todos têm
        programacao = _preenchido(linha["Programação"])
        # O volume é o total de cada operador, repetido nas linhas de todas as mercadorias dele
        parcela = f"{programacao}/{linha['Operador']}"
        return Anuncio(
            chaves=(programacao,),
            imo=linha["IMO"],
            nome=_nome(linha["Embarcação"]),
            comprimento_m=_positivo(_decimal(linha["LOA"])),
            calado_m=_positivo(_decimal(linha["Cal. Cheg."])),
            chegada_prevista=_data(linha["ETA"]),
            lotes=(Lote(_descricao(mercadoria), tipo, volume, parcela),),
            # O porte vem em toneladas; a capacidade dos porta-contêineres é em unidades
            capacidade=None if tipo == TipoCarga.CONTEINERES else _positivo(_decimal(linha["DWT"])),
        )


def criar_listas(http: httpx2.Client) -> dict[str, ListaDeNavios]:
    """Os portos com importação. Os outros não publicam o comprimento nem o calado."""
    return {"santos": ListaDeSantos(http), "paranagua": ListaDeParanagua(http)}


class _LeitorDeTabelas(HTMLParser):
    """Lê as tabelas da página. Uma célula com `rowspan` é repetida nas linhas que ocupa."""

    def __init__(self) -> None:
        super().__init__()
        self.tabelas: list[list[list[str]]] = []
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


def _tabelas(html: str) -> list[list[list[str]]]:
    """As tabelas com título, cabeçalho e ao menos uma linha."""
    leitor = _LeitorDeTabelas()
    leitor.feed(html)
    return [
        tabela
        for tabela in ([linha for linha in tabela if linha] for tabela in leitor.tabelas)
        if len(tabela) > 2
    ]


def _data(texto: str) -> datetime:
    return datetime.strptime(texto, "%d/%m/%Y %H:%M").replace(tzinfo=BRASILIA).astimezone(UTC)


def _decimal(texto: str) -> float:
    return float(texto.replace(".", "").replace(",", "."))


def _positivo(valor: float) -> float:
    if valor <= 0:
        raise ValueError("medida não informada")
    return valor


def _preenchido(texto: str) -> str:
    if not texto:
        raise ValueError("número da viagem não informado")
    return texto


def _descricao(mercadoria: str) -> str:
    """As páginas usam só maiúsculas. Siglas, como GLP e MAP, ficam como estão."""
    return mercadoria if len(mercadoria) <= 3 else mercadoria.capitalize()


def _nome(texto: str) -> str:
    """Tira a marca do Registro Especial Brasileiro, como em "TARUCA (REB)"."""
    return _preenchido(re.sub(r"\s*\(REB\b.*?\)", "", texto))
