"""Navios esperados, fundeados e atracados que as autoridades portuárias publicam em HTML.

Não há API oficial. Quando uma página muda de formato, o leitor lança `ListaIndisponivel` em vez
de gravar dados trocados. Linhas sem o mínimo para uma escala, como as de embarcações de apoio, são
ignoradas. O que o porto não informa fica None: nada é estimado aqui, a não ser as unidades de
contêiner em Santos.
"""

import re
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from html.parser import HTMLParser
from unicodedata import normalize
from zoneinfo import ZoneInfo

import httpx2

from app.dominio.anuncio import Anuncio, Leitura, Lote, juntar_viagens, tipo_da_mercadoria
from app.dominio.escala import SituacaoDaEscala, TipoCarga, imo_valido

BRASILIA = ZoneInfo("America/Sao_Paulo")
TIMEOUT_S = 30.0
# Santos só informa o peso dos contêineres, quase sempre múltiplo de 18. A quantidade é uma
# estimativa nossa, e as telas dizem isso (`ESTIMAM_CONTEINERES`)
TONELADAS_POR_CONTEINER = 18

Linha = dict[str, str]


class ListaIndisponivel(Exception):
    pass


class ListaDeNavios(ABC):
    def __init__(self, http: httpx2.Client) -> None:
        self._http = http

    @abstractmethod
    def buscar(self, agora: datetime) -> Leitura:
        """Lança `ListaIndisponivel` se alguma das páginas não puder ser lida."""

    def _pagina(self, url: str) -> list[list[list[str]]]:
        try:
            resposta = self._http.get(url, timeout=TIMEOUT_S)
            resposta.raise_for_status()
        except httpx2.HTTPStatusError as erro:
            raise ListaIndisponivel(f"HTTP {erro.response.status_code}") from erro
        except httpx2.HTTPError as erro:
            raise ListaIndisponivel(type(erro).__name__) from erro
        return _tabelas(resposta.text)


@dataclass(frozen=True, slots=True)
class _Identidade:
    """Os números de um navio e da viagem dele, que cada página de Santos dá em parte."""

    imo: str | None = None
    chaves: tuple[str, ...] = ()


class ListaDeSantos(ListaDeNavios):
    base = (
        "https://www.portodesantos.com.br/informacoes-operacionais/operacoes-portuarias/"
        "navegacao-e-movimento-de-navios/"
    )

    def buscar(self, agora: datetime) -> Leitura:
        previstos = _linhas(self._pagina(f"{self.base}navios-esperados-carga/"), titulo=True)
        fundeados = _linhas(self._pagina(f"{self.base}navios-fundeados/"))
        programados = _linhas(self._pagina(f"{self.base}atracacoes-programadas/"), titulo=True)
        atracados = _linhas(self._pagina(f"{self.base}atracados-porto-terminais/"))
        try:
            esperados = _ler_todas(previstos, lambda linha: self._esperado(linha, agora))
            identidades = self._identidades(previstos, programados)
            na_fila = _ler_todas(fundeados, lambda linha: self._fundeado(linha, identidades))
            no_berco, sem_carga = self._atracados(atracados, programados, esperados)
        except KeyError as erro:
            raise ListaIndisponivel(f"falta a coluna {erro}") from erro
        _exigir(esperados, na_fila, no_berco)
        return Leitura(juntar_viagens([*esperados, *na_fila, *no_berco]), sem_carga)

    def _esperado(self, linha: Linha, agora: datetime) -> Anuncio | None:
        dia, _, hora = linha["Cheg/Arrival"].partition(" ")
        chegada = _data(f"{dia} {hora[:5] or '00:00'}")
        # Quem passou do dia sem confirmar aparece com a data de ontem, sem hora
        if not hora and chegada.astimezone(BRASILIA).date() < agora.astimezone(BRASILIA).date():
            return None
        imo = linha["IMO"].removeprefix("0")
        if not imo_valido(imo):
            return None
        chaves = (_preenchido(linha["DUV"]), *_viagem(linha["Viagem"]))
        return replace(self._navio(linha, "Mercadoria", chaves), imo=imo, chegada_prevista=chegada)

    def _fundeado(self, linha: Linha, identidades: Mapping[str, _Identidade]) -> Anuncio | None:
        [viagem] = _viagem(linha["Viagem"]) or [_preenchido("")]
        identidade = identidades.get(viagem, _Identidade())
        chaves = tuple(dict.fromkeys((*identidade.chaves, viagem)))
        return replace(
            self._navio(linha, "Tipo", chaves),
            imo=identidade.imo,
            situacao=SituacaoDaEscala.NA_FILA,
            chegou_em=_data(linha["Cheg/Arrival"][:16]),
        )

    def _navio(self, linha: Linha, coluna_da_carga: str, chaves: tuple[str, ...]) -> Anuncio:
        comprimento, calado = linha["Com/Len"].split("\n")
        # Embarque em uma linha da célula, descarga na outra
        pares = zip(linha[coluna_da_carga].split("\n"), linha["Peso"].split("\n"), strict=True)
        return Anuncio(
            chaves=chaves,
            imo=None,
            nome=_nome(linha["Navio"]),
            comprimento_m=_positivo(float(comprimento)),
            calado_m=_positivo(float(calado)),
            chegada_prevista=None,
            lotes=tuple(
                lote
                for i, (nome, peso) in enumerate(pares)
                if (lote := _lote_de_santos(nome, peso, f"{chaves[0]}/{i}"))
            ),
            bandeira=linha["Bandeira"] or None,
            berco=linha["Terminal"] or None,
        )

    def _identidades(self, *listas: Iterable[Linha]) -> dict[str, _Identidade]:
        """O IMO e o DUV de cada viagem, pelo número dela, que as páginas têm em comum."""
        identidades = {}
        for linha in (linha for lista in listas for linha in lista):
            imo = linha["IMO"].removeprefix("0")
            for viagem in _viagem(linha["Viagem"]):
                chaves = tuple(filter(None, (linha["DUV"], viagem)))
                identidades[viagem] = _Identidade(imo if imo_valido(imo) else None, chaves)
        return identidades

    def _atracados(
        self, linhas: list[Linha], programados: list[Linha], esperados: list[Anuncio]
    ) -> tuple[list[Anuncio], dict[str, str]]:
        """A página dos atracados só tem o nome do navio, o berço e a carga.

        O IMO e a viagem vêm da programação de atracações, quando o navio ainda aparece nela.
        """
        anuncios: list[Anuncio] = []
        sem_carga: dict[str, str] = {}
        for linha in linhas:
            nome, local = _nome(linha["Navio"]), linha["Local"]
            volume = _peso(linha["Desc."]) + _peso(linha["Emb."])
            lote = _lote_de_santos(linha["Carga"], str(volume), "")
            if lote is None:
                sem_carga[berco_de_santos(local)] = nome
                continue
            do_navio = [p for p in programados if _nome(p["Navio"] or "-") == nome]
            identidades = self._identidades(do_navio)
            imos = {i.imo for i in identidades.values() if i.imo}
            # Com duas viagens programadas, não dá para saber qual é a atual
            chaves = next(iter(identidades.values())).chaves if len(identidades) == 1 else ()
            imo = imos.pop() if len(imos) == 1 else None
            medidas = next((e for e in esperados if imo and e.imo == imo), None)
            anuncios.append(
                Anuncio(
                    chaves=chaves,
                    imo=imo,
                    nome=nome,
                    comprimento_m=medidas and medidas.comprimento_m,
                    # O calado é de cada viagem
                    calado_m=medidas.calado_m
                    if medidas and set(chaves) & set(medidas.chaves)
                    else None,
                    chegada_prevista=None,
                    lotes=(lote,),
                    situacao=SituacaoDaEscala.ATRACADA,
                    berco=berco_de_santos(local),
                )
            )
        return anuncios, sem_carga


def _lote_de_santos(mercadoria: str, peso: str, parcela: str) -> Lote | None:
    volume = _peso(peso)
    # O porto escreve 1 quando o peso não foi informado
    if volume <= 1:
        return None
    tipo = tipo_da_mercadoria(mercadoria)
    if tipo == TipoCarga.CONTEINERES:
        volume = float(max(round(volume / TONELADAS_POR_CONTEINER), 1))
    return tipo and Lote(_descricao(mercadoria), tipo, volume, parcela)


def _peso(texto: str) -> float:
    return float(texto or 0)


def _viagem(texto: str) -> list[str]:
    """O número da viagem, escrito como "5744-1\\n2026" em uma página e "5744/2026" em outra."""
    partes = re.fullmatch(r"(\d+)(?:-[\d-])?[/\n](\d{4})", texto)
    return [f"{partes[1]}/{partes[2]}"] if partes else []


_TRECHOS_DE_SANTOS = {
    "ALAMOA": "Alamoa",
    "ARMAZEM": "Armazém",
    "CORTE": "Corte",
    "CUTRALE": "Cutrale",
    "I. BARNABE": "Ilha Barnabé",
    "OESTE": "Oeste",
    "SABOO": "Saboó",
    "TECON": "Tecon",
    "ULTRAFERTIL": "Ultrafértil",
    "VALONGO": "Valongo",
}
_ROMANOS = {"I": "1", "II": "2", "III": "3", "IV": "4", "V": "5"}


def berco_de_santos(local: str) -> str:
    """Escreve "ALAMOA II" como "Alamoa 2" e "ARMAZEM13/14" como "Armazém 13/14"."""
    nome = re.sub(r"^ARMAZEM(?=\d)", "ARMAZEM ", local.strip())
    for trecho, escrito in _TRECHOS_DE_SANTOS.items():
        nome = re.sub(rf"(?<!\w){re.escape(trecho)}(?!\w)", escrito, nome)
    inicio, _, fim = nome.rpartition(" ")
    return f"{inicio} {_ROMANOS[fim]}" if inicio and fim in _ROMANOS else nome


class ListaDeParanagua(ListaDeNavios):
    url = "https://www.appaweb.appa.pr.gov.br/appaweb/pesquisa.aspx?WCI=relLineUpRetroativo"

    # Os títulos das tabelas da página. "Programado" é quem já tem berço, tendo chegado ou não
    situacoes: Mapping[str, SituacaoDaEscala] = {
        "ATRACADOS": SituacaoDaEscala.ATRACADA,
        "PROGRAMADOS": SituacaoDaEscala.ESPERADA,
        "AO LARGO PARA REATRACACAO": SituacaoDaEscala.NA_FILA,
        "AO LARGO": SituacaoDaEscala.NA_FILA,
        "ESPERADOS": SituacaoDaEscala.ESPERADA,
        "DESPACHADOS": SituacaoDaEscala.CONCLUIDA,
    }

    def buscar(self, agora: datetime) -> Leitura:
        anuncios: list[Anuncio] = []
        sem_carga: dict[str, str] = {}
        lidas = set()
        try:
            for titulo, colunas, *linhas in self._pagina(self.url):
                situacao = self.situacoes.get(_sem_acentos(titulo[0]))
                if situacao is None:
                    continue
                lidas.add(situacao)
                # Sem acentos: a mesma coluna tem dois nomes, "Desatracação" e "Desatracacao"
                nomes = [_sem_acentos(coluna) for coluna in colunas]
                tabela = [dict(zip(nomes, linha, strict=False)) for linha in linhas]
                lidos = _ler_todas(tabela, lambda linha, s=situacao: self._ler(linha, s))
                anuncios += lidos
                if situacao == SituacaoDaEscala.ATRACADA:
                    com_carga = {anuncio.berco for anuncio in lidos}
                    sem_carga = {
                        linha["BERCO"]: _nome(linha["EMBARCACAO"])
                        for linha in tabela
                        if linha["BERCO"] not in com_carga
                    }
        except KeyError as erro:
            raise ListaIndisponivel(f"falta a coluna {erro}") from erro
        if faltam := {SituacaoDaEscala.ATRACADA, SituacaoDaEscala.NA_FILA} - lidas:
            raise ListaIndisponivel(f"faltam as tabelas de {', '.join(sorted(faltam))}")
        _exigir(anuncios)
        return Leitura(juntar_viagens(anuncios), sem_carga)

    def _ler(self, linha: Linha, situacao: SituacaoDaEscala) -> Anuncio | None:
        mercadoria = linha["MERCADORIA"]
        quantidade, _, unidade = linha["PREVISTO"].partition(" ")
        volume = _decimal(quantidade)
        tipo = tipo_da_mercadoria(mercadoria)
        # Contêineres vêm em movimentos, e o resto, em toneladas
        if tipo is None or volume <= 1 or (tipo == TipoCarga.CONTEINERES) != (unidade == "Movs."):
            return None
        if not imo_valido(linha["IMO"]):
            return None
        # Nem todo navio já tem o DUV; o número da programação, todos têm
        programacao = _preenchido(linha["PROGRAMACAO"])
        # O volume é o total de cada operador, repetido nas linhas de todas as mercadorias dele
        parcela = f"{programacao}/{linha['OPERADOR']}"
        esperado = situacao == SituacaoDaEscala.ESPERADA
        chegada = _data_se_houver(linha.get("CHEGADA"))
        if esperado and chegada:  # programado que já está fundeado
            situacao = SituacaoDaEscala.NA_FILA
        previsao = _data(linha["ETA"]) if esperado and "ETA" in linha else None
        # Só as tabelas de quem ainda vai atracar trazem o calado
        calado = linha.get("CAL. CHEG.")
        return Anuncio(
            chaves=(programacao,),
            imo=linha["IMO"],
            nome=_nome(linha["EMBARCACAO"]),
            comprimento_m=_positivo(_decimal(linha["LOA"])),
            calado_m=_positivo(_decimal(calado)) if calado else None,
            chegada_prevista=previsao,
            lotes=(Lote(_descricao(mercadoria), tipo, volume, parcela),),
            # O porte vem em toneladas; a capacidade dos porta-contêineres é em unidades
            capacidade=None if tipo == TipoCarga.CONTEINERES else _positivo(_decimal(linha["DWT"])),
            situacao=situacao,
            berco=linha["BERCO"] or None,
            chegou_em=chegada,
            atracou_em=_data_se_houver(linha.get("ATRACACAO")),
            saiu_em=_data_se_houver(linha.get("DESATRACACAO")),
        )


def _linhas(tabelas: list[list[list[str]]], *, titulo: bool = False) -> list[Linha]:
    """As linhas das tabelas de navios, com os valores pelo nome da coluna."""
    linhas = []
    for tabela in tabelas:
        colunas, *valores = tabela[1:] if titulo else tabela
        # O cabeçalho traz o nome em português e, nas outras linhas, em inglês e espanhol
        nomes = [coluna.split("\n")[0] for coluna in colunas]
        if "Navio" not in nomes:  # os totais, no fim da página
            continue
        linhas += [dict(zip(nomes, linha, strict=False)) for linha in valores]
    return linhas


def _ler_todas(linhas: Iterable[Linha], ler: Callable[[Linha], Anuncio | None]) -> list[Anuncio]:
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


def _exigir(*listas: list[Anuncio]) -> None:
    # Uma lista vazia nunca aconteceu; é mais provável que a página tenha mudado
    if not all(listas):
        raise ListaIndisponivel("nenhum navio reconhecido")


def criar_listas(http: httpx2.Client) -> dict[str, ListaDeNavios]:
    """Os portos com importação, os que publicam o itinerário completo dos navios."""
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
    """As tabelas com cabeçalho e ao menos uma linha."""
    leitor = _LeitorDeTabelas()
    leitor.feed(html)
    return [
        tabela
        for tabela in ([linha for linha in tabela if linha] for tabela in leitor.tabelas)
        if len(tabela) > 1
    ]


def _data(texto: str) -> datetime:
    return datetime.strptime(texto, "%d/%m/%Y %H:%M").replace(tzinfo=BRASILIA).astimezone(UTC)


def _data_se_houver(texto: str | None) -> datetime | None:
    return _data(texto) if texto else None


def _sem_acentos(texto: str) -> str:
    return normalize("NFKD", texto).encode("ascii", "ignore").decode().upper()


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
    """Tira o que vem depois do nome, como em "TARUCA (REB)" e em "MALAMIR", já programado."""
    return _preenchido(re.split(r" \(REB|\n", texto)[0].strip())
