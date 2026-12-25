"""Leitura das páginas dos portos, com trechos das originais de 24/12/2026 em `listas/`."""

from datetime import UTC, datetime
from pathlib import Path

import httpx2
import pytest

from app.dominio.anuncio import Anuncio
from app.integracoes.listas_de_navios import ListaDeNavios, ListaIndisponivel, criar_listas

AGORA = datetime(2026, 12, 24, 18, tzinfo=UTC)


def pagina(porto: str) -> str:
    return (Path(__file__).parent / "listas" / f"{porto}.html").read_text(encoding="utf-8")


def lista(porto: str, html: str, status: int = 200) -> ListaDeNavios:
    transporte = httpx2.MockTransport(lambda _: httpx2.Response(status, html=html))
    return criar_listas(httpx2.Client(transport=transporte))[porto]


def ler(porto: str) -> dict[str, Anuncio]:
    return {anuncio.nome: anuncio for anuncio in lista(porto, pagina(porto)).buscar(AGORA)}


def test_santos() -> None:
    navios = ler("santos")

    # Ficam de fora: DART e GRANDE DAKAR, com a data vencida; HOEGH GIANT, sem o peso; e
    # DRATEC XXI, uma barcaça sem IMO válido
    assert set(navios) == {
        "CLARITY",
        "KOSZALIN",
        "ETERNITY DIVA",
        "LONDON I",
        "CMA CGM SANTOS",
        "MSC DARIA",
    }
    london = navios["LONDON I"]
    assert (london.imo, london.chaves, london.bandeira) == ("1030870", ("613042026",), "LIBERIANA")
    assert (london.comprimento_m, london.calado_m, london.capacidade) == (229, 12.2, None)
    assert london.chegada_prevista == datetime(2026, 12, 28, 9, tzinfo=UTC)
    assert (london.tipo_carga, london.volume) == ("GRANEL_SOLIDO", 65000)
    # Embarca 54 mil toneladas e descarrega 3600, a 18 por contêiner
    assert (navios["MSC DARIA"].tipo_carga, navios["MSC DARIA"].volume) == ("CONTEINERES", 3200)
    # Só com a data de hoje, sem hora
    assert navios["CMA CGM SANTOS"].chegada_prevista == datetime(2026, 12, 24, 3, tzinfo=UTC)
    assert navios["CMA CGM SANTOS"].chaves == ("611852026",)
    # Descarrega adubo e embarca milho, em duas linhas da página
    assert navios["ETERNITY DIVA"].volume == 151070


def test_paranagua() -> None:
    navios = ler("paranagua")

    # MSC INGRID já está atracado, e LE BOREAL é um cruzeiro
    assert set(navios) == {"MAERSK LA PAZ", "CHAMPION CORNELIA", "MARTIN", "AEGEAN C"}
    martin = navios["MARTIN"]
    assert (martin.imo, martin.chaves) == ("9441350", ("81388",))
    assert (martin.comprimento_m, martin.capacidade, martin.calado_m) == (189.99, 57809, 11.65)
    assert martin.chegada_prevista == datetime(2026, 12, 28, 11, tzinfo=UTC)
    # Cinco linhas para dois operadores: cada um repete o próprio total em todas as mercadorias
    assert martin.volume == 23221 + 15600
    assert martin.mercadorias == "Ureia, Nitrato de amonio, Cloreto de potassio"
    assert navios["CHAMPION CORNELIA"].volume == 16607 + 27120
    # O porte em toneladas não diz quantos contêineres cabem
    assert (navios["MAERSK LA PAZ"].volume, navios["MAERSK LA PAZ"].capacidade) == (600, None)


@pytest.mark.parametrize("porto", ["santos", "paranagua"])
@pytest.mark.parametrize(
    ("troca", "status"),
    [
        (("IMO", "Registro"), 200),
        (("<table", "<div"), 200),
        (("", ""), 503),
    ],
)
def test_pagina_mudou_ou_fora_do_ar(porto: str, troca: tuple[str, str], status: int) -> None:
    html = pagina(porto).replace(*troca) if troca[0] else ""

    with pytest.raises(ListaIndisponivel):
        lista(porto, html, status).buscar(AGORA)
