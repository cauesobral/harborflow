"""Porto de Santos: quatro páginas, ligadas pelo número da viagem."""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime

from app.dominio.anuncio import Anuncio, Leitura, Lote, juntar_viagens, tipo_da_mercadoria
from app.dominio.escala import SituacaoDaEscala, TipoCarga, imo_valido
from app.integracoes.listas_de_navios.base import (
    Linha,
    ListaDeNavios,
    ListaIndisponivel,
    exigir_navios,
    ler_todas,
)
from app.integracoes.listas_de_navios.tabelas import Tabela
from app.integracoes.listas_de_navios.valores import (
    BRASILIA,
    descricao,
    exigir_positivo,
    exigir_preenchido,
    ler_data,
    ler_nome,
)

# O porto só informa o peso dos contêineres, quase sempre múltiplo de 18. A quantidade é uma
# estimativa nossa, e as telas dizem isso (`ESTIMAM_CONTEINERES`)
TONELADAS_POR_CONTEINER = 18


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
            esperados = ler_todas(previstos, lambda linha: self._esperado(linha, agora))
            identidades = self._identidades(previstos, programados)
            na_fila = ler_todas(fundeados, lambda linha: self._fundeado(linha, identidades))
            no_berco, sem_carga = self._atracados(atracados, programados, esperados)
        except KeyError as erro:
            raise ListaIndisponivel(f"falta a coluna {erro}") from erro
        exigir_navios(esperados, na_fila, no_berco)
        return Leitura(juntar_viagens([*esperados, *na_fila, *no_berco]), sem_carga)

    def _esperado(self, linha: Linha, agora: datetime) -> Anuncio | None:
        dia, _, hora = linha["Cheg/Arrival"].partition(" ")
        chegada = ler_data(f"{dia} {hora[:5] or '00:00'}")
        # Quem passou do dia sem confirmar aparece com a data de ontem, sem hora
        if not hora and chegada.astimezone(BRASILIA).date() < agora.astimezone(BRASILIA).date():
            return None
        imo = linha["IMO"].removeprefix("0")
        if not imo_valido(imo):
            return None
        chaves = (exigir_preenchido(linha["DUV"]), *_viagem(linha["Viagem"]))
        return replace(self._navio(linha, "Mercadoria", chaves), imo=imo, chegada_prevista=chegada)

    def _fundeado(self, linha: Linha, identidades: Mapping[str, _Identidade]) -> Anuncio | None:
        [viagem] = _viagem(linha["Viagem"]) or [exigir_preenchido("")]
        identidade = identidades.get(viagem, _Identidade())
        chaves = tuple(dict.fromkeys((*identidade.chaves, viagem)))
        return replace(
            self._navio(linha, "Tipo", chaves),
            imo=identidade.imo,
            situacao=SituacaoDaEscala.NA_FILA,
            chegou_em=ler_data(linha["Cheg/Arrival"][:16]),
        )

    def _navio(self, linha: Linha, coluna_da_carga: str, chaves: tuple[str, ...]) -> Anuncio:
        comprimento, calado = linha["Com/Len"].split("\n")
        # Embarque em uma linha da célula, descarga na outra
        pares = zip(linha[coluna_da_carga].split("\n"), linha["Peso"].split("\n"), strict=True)
        return Anuncio(
            chaves=chaves,
            imo=None,
            nome=ler_nome(linha["Navio"]),
            comprimento_m=exigir_positivo(float(comprimento)),
            calado_m=exigir_positivo(float(calado)),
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
            nome, local = ler_nome(linha["Navio"]), linha["Local"]
            volume = _peso(linha["Desc."]) + _peso(linha["Emb."])
            lote = _lote_de_santos(linha["Carga"], str(volume), "")
            if lote is None:
                sem_carga[berco_de_santos(local)] = nome
                continue
            do_navio = [p for p in programados if ler_nome(p["Navio"] or "-") == nome]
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
                    comprimento_m=medidas.comprimento_m if medidas else None,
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


def _linhas(tabelas: list[Tabela], *, titulo: bool = False) -> list[Linha]:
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


def _lote_de_santos(mercadoria: str, peso: str, parcela: str) -> Lote | None:
    volume = _peso(peso)
    # O porto escreve 1 quando o peso não foi informado
    if volume <= 1:
        return None
    tipo = tipo_da_mercadoria(mercadoria)
    if tipo == TipoCarga.CONTEINERES:
        volume = float(max(round(volume / TONELADAS_POR_CONTEINER), 1))
    return Lote(descricao(mercadoria), tipo, volume, parcela) if tipo else None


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
