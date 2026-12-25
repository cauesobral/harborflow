from datetime import UTC, datetime, timedelta

import pytest

from app.dominio.anuncio import Anuncio, Lote, juntar_viagens, tipo_da_mercadoria
from app.dominio.escala import TipoCarga

NATAL = datetime(2026, 12, 25, 12, tzinfo=UTC)
SOJA = Lote("Soja", TipoCarga.GRANEL_SOLIDO, 60000, "a")


def anuncio(chave: str, dias: float = 0, *lotes: Lote) -> Anuncio:
    return Anuncio(
        chaves=(chave,),
        imo="9074729",
        nome="Aurora",
        comprimento_m=200,
        calado_m=12,
        chegada_prevista=NATAL + timedelta(days=dias),
        lotes=lotes or (SOJA,),
    )


@pytest.mark.parametrize(
    ("mercadoria", "tipo"),
    [
        ("CONTÊINERES (CONTENTORES) INCL", TipoCarga.CONTEINERES),
        ("AUTOMÓVEIS DE PASSAGEIROS E OU", TipoCarga.CARGA_GERAL),
        ("PAPEL E CELULOSE", TipoCarga.CARGA_GERAL),
        ("OLEO DE MILHO", TipoCarga.GRANEL_LIQUIDO),
        ("SUCOS CITRICOS A GRANEL", TipoCarga.GRANEL_LIQUIDO),
        ("GLP", TipoCarga.GRANEL_LIQUIDO),
        ("AÇÚCAR", TipoCarga.GRANEL_SOLIDO),
        ("MAP", TipoCarga.GRANEL_SOLIDO),
        ("PASSAGEIROS", None),
        ("CONSUMO DE BORDO", None),
        ("OUTROS", None),
    ],
)
def test_tipo_da_mercadoria(mercadoria: str, tipo: TipoCarga | None) -> None:
    assert tipo_da_mercadoria(mercadoria) == tipo


def test_descarga_e_embarque_viram_uma_viagem() -> None:
    adubo = Lote("Fertilizantes", TipoCarga.GRANEL_SOLIDO, 30000, "b")

    [viagem] = juntar_viagens([anuncio("2", 1, SOJA), anuncio("1", 0, adubo)])

    assert viagem.chaves == ("1", "2")
    assert viagem.chegada_prevista == NATAL
    assert viagem.volume == 90000
    assert viagem.mercadorias == "Fertilizantes, Soja"


def test_registro_refeito_nao_dobra_a_carga() -> None:
    outra_parcela = Lote("Soja", TipoCarga.GRANEL_SOLIDO, 60000, "b")

    [viagem] = juntar_viagens([anuncio("1"), anuncio("2", 0, outra_parcela)])

    assert viagem.volume == 60000


def test_viagens_distantes_continuam_separadas() -> None:
    assert len(juntar_viagens([anuncio("1"), anuncio("2", 3.1)])) == 2


def test_com_varias_cargas_vale_a_que_demora_mais() -> None:
    conteineres = Lote("Conteineres", TipoCarga.CONTEINERES, 600, "a")  # 10 h
    veiculos = Lote("Veiculos", TipoCarga.CARGA_GERAL, 1000, "b")  # 5 h

    viagem = anuncio("1", 0, veiculos, conteineres)

    assert (viagem.tipo_carga, viagem.volume) == (TipoCarga.CONTEINERES, 600)
