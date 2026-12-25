"""Leitura das páginas dos portos, com trechos das originais de 24/12/2026 em `listas/`."""

from datetime import UTC, datetime
from pathlib import Path

import httpx2
import pytest

from app.dominio.anuncio import Anuncio, Leitura
from app.integracoes.listas_de_navios import (
    ListaDeNavios,
    ListaIndisponivel,
    berco_de_santos,
    criar_listas,
)

AGORA = datetime(2026, 12, 24, 18, tzinfo=UTC)
# Um trecho do endereço de cada página, e o arquivo dela
PAGINAS = {
    "navios-esperados": "santos-esperados",
    "navios-fundeados": "santos-fundeados",
    "atracacoes-programadas": "santos-programados",
    "atracados-porto": "santos-atracados",
    "appaweb": "paranagua",
}


def lista(
    porto: str, troca: tuple[str, str] = ("", ""), pagina: str = "", status: int = 200
) -> ListaDeNavios:
    """Troca um texto na página informada, ou responde com outro status no lugar dela."""

    def responder(pedido: httpx2.Request) -> httpx2.Response:
        arquivo = next(nome for trecho, nome in PAGINAS.items() if trecho in str(pedido.url))
        html = (Path(__file__).parent / "listas" / f"{arquivo}.html").read_text(encoding="utf-8")
        if arquivo != pagina:
            return httpx2.Response(200, html=html)
        return httpx2.Response(status, html=html.replace(*troca))

    return criar_listas(httpx2.Client(transport=httpx2.MockTransport(responder)))[porto]


def ler(porto: str, situacao: str) -> dict[str, Anuncio]:
    leitura = lista(porto).buscar(AGORA)
    return {a.nome: a for a in leitura.anuncios if a.situacao == situacao}


def test_esperados_em_santos() -> None:
    navios = ler("santos", "ESPERADA")

    # Ficam de fora: DART e GRANDE DAKAR, com a data vencida; HOEGH GIANT, sem o peso;
    # DRATEC XXI, uma barcaça sem IMO válido; CLARITY e ETERNITY DIVA, que já fundearam
    assert set(navios) == {"KOSZALIN", "LONDON I", "CMA CGM SANTOS", "MSC DARIA"}
    london = navios["LONDON I"]
    assert (london.imo, london.chaves[0], london.bandeira) == ("1030870", "613042026", "LIBERIANA")
    assert (london.comprimento_m, london.calado_m, london.capacidade) == (229, 12.2, None)
    assert london.chegada_prevista == datetime(2026, 12, 28, 9, tzinfo=UTC)
    assert (london.tipo_carga, london.volume) == ("GRANEL_SOLIDO", 65000)
    # Embarca 54 mil toneladas e descarrega 3600, a 18 por contêiner
    assert (navios["MSC DARIA"].tipo_carga, navios["MSC DARIA"].volume) == ("CONTEINERES", 3200)
    # Só com a data de hoje, sem hora
    assert navios["CMA CGM SANTOS"].chegada_prevista == datetime(2026, 12, 24, 3, tzinfo=UTC)
    assert navios["CMA CGM SANTOS"].chaves[0] == "611852026"


def test_fundeados_em_santos() -> None:
    navios = ler("santos", "NA_FILA")

    # GUAJARA e HOEGH GIANT estão fundeados desde 2024, sem carga a operar
    assert set(navios) == {"CLARITY", "ETERNITY DIVA", "MALAMIR", "DONA ISA"}
    # O IMO e o DUV vêm das outras páginas, pelo número da viagem
    clarity = navios["CLARITY"]
    assert (clarity.imo, clarity.chaves) == ("9416381", ("509562026", "5011/2026"))
    assert clarity.chegou_em == datetime(2026, 11, 4, 3, 24, tzinfo=UTC)
    assert (navios["MALAMIR"].imo, navios["MALAMIR"].calado_m) == ("9555151", 9)
    assert (navios["DONA ISA"].imo, navios["DONA ISA"].chaves) == (None, ("5336/2026",))
    # Descarrega adubo e embarca milho, em duas linhas da página
    assert navios["ETERNITY DIVA"].volume == 151070


def test_atracados_em_santos() -> None:
    leitura = lista("santos").buscar(AGORA)
    navios = {a.nome: a for a in leitura.anuncios if a.situacao == "ATRACADA"}

    assert set(navios) == {"KLARA", "JAKARTA", "DOUKATO", "LE HAVRE"}
    jakarta = navios["JAKARTA"]
    assert (jakarta.imo, jakarta.chaves) == ("9413523", ("586262026", "5613/2026"))
    assert (jakarta.berco, jakarta.volume) == ("Alamoa 1", 60000)
    # O que o porto não publica fica sem valor
    assert (jakarta.comprimento_m, jakarta.calado_m) == (None, None)
    assert (jakarta.chegou_em, jakarta.atracou_em) == (None, None)
    assert (navios["KLARA"].imo, navios["KLARA"].chaves) == (None, ())
    # Um navio que só abastece ocupa o berço sem ter carga
    assert leitura.sem_carga == {"Corte": "CASTILLO DE TEBRA"}


@pytest.mark.parametrize(
    ("local", "berco"),
    [
        ("ALAMOA IV", "Alamoa 4"),
        ("ARMAZEM 12A", "Armazém 12A"),
        ("ARMAZEM 35.1", "Armazém 35.1"),
        ("ARMAZEM13/14", "Armazém 13/14"),
        ("I. BARNABE OESTE", "Ilha Barnabé Oeste"),
        ("TECON 1.2", "Tecon 1.2"),
        ("TECON III", "Tecon 3"),
        ("TGG", "TGG"),
    ],
)
def test_nome_do_berco_em_santos(local: str, berco: str) -> None:
    assert berco_de_santos(local) == berco


def test_esperados_em_paranagua() -> None:
    navios = ler("paranagua", "ESPERADA")

    # LE BOREAL e MSC MUSICA são cruzeiros
    assert set(navios) == {"MAERSK LA PAZ", "CHAMPION CORNELIA", "MARTIN", "AEGEAN C", "CARDIFF"}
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
    # Programado para um berço, mas a página não diz quando chega
    assert navios["CARDIFF"].chegada_prevista is None


def test_fila_em_paranagua() -> None:
    navios = ler("paranagua", "NA_FILA")

    # FORZA DORIA tem outra carga na fila, mas já está atracado
    assert set(navios) == {"MARPESSA", "BRASILIA HIGHWAY", "CHARLINE"}
    marpessa = navios["MARPESSA"]
    assert marpessa.chegou_em == datetime(2026, 12, 13, 23, 30, tzinfo=UTC)
    assert (marpessa.berco, marpessa.calado_m) == ("209", 10.7)
    # Já operou uma parte da carga e voltou a fundear
    charline = navios["CHARLINE"]
    assert (charline.berco, charline.chegou_em) == ("141", None)
    assert charline.atracou_em == datetime(2026, 12, 23, 7, 25, tzinfo=UTC)
    assert charline.saiu_em == datetime(2026, 12, 24, 10, 30, tzinfo=UTC)


def test_atracados_e_despachados_em_paranagua() -> None:
    navios = ler("paranagua", "ATRACADA")

    assert set(navios) == {"MSC INGRID", "HORIZON EKAVI", "FORZA DORIA"}
    horizon = navios["HORIZON EKAVI"]
    assert (horizon.berco, horizon.volume, horizon.calado_m) == ("141", 29111, None)
    assert horizon.atracou_em == datetime(2026, 12, 24, 13, 45, tzinfo=UTC)
    assert navios["FORZA DORIA"].chaves == ("81226", "81225")

    navios = ler("paranagua", "CONCLUIDA")
    assert set(navios) == {"GOOD PROSPECT", "AVRA"}
    assert navios["AVRA"].saiu_em == datetime(2026, 12, 23, 17, 45, tzinfo=UTC)


def test_navio_de_passageiros_ocupa_o_berco() -> None:
    troca = ("OUTS.ACUCARES", "PASSAGEIROS")
    leitura: Leitura = lista("paranagua", troca, "paranagua").buscar(AGORA)

    assert leitura.sem_carga == {"204": "FORZA DORIA"}


@pytest.mark.parametrize("pagina", PAGINAS.values())
def test_pagina_fora_do_ar(pagina: str) -> None:
    porto = pagina.partition("-")[0]

    with pytest.raises(ListaIndisponivel, match="HTTP 503"):
        lista(porto, pagina=pagina, status=503).buscar(AGORA)


@pytest.mark.parametrize(
    ("pagina", "troca"),
    [
        ("santos-esperados", ("IMO", "Registro")),
        ("santos-programados", ("DUV", "Registro")),
        ("santos-fundeados", ("Viagem", "Registro")),
        ("santos-fundeados", ("<table", "<div")),
        ("santos-atracados", ("Local", "Registro")),
        ("santos-atracados", ("<table", "<div")),
        ("paranagua", ("IMO", "Registro")),
        ("paranagua", ("<table", "<div")),
        ("paranagua", ("ATRACADOS", "NO BERÇO")),
    ],
)
def test_pagina_mudou_de_formato(pagina: str, troca: tuple[str, str]) -> None:
    porto = pagina.partition("-")[0]

    with pytest.raises(ListaIndisponivel):
        lista(porto, troca, pagina).buscar(AGORA)
