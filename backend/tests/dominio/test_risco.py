import pytest

from app.dominio.risco import (
    CondicaoClimatica,
    CondicoesDoPorto,
    EventoDeRisco,
    JanelaDeMare,
    LimitesDeAlerta,
    NivelDeImpacto,
    StatusDeRisco,
)
from tests.dominio.fabricas import escala

LIMITES = LimitesDeAlerta(vento_critico_ms=15.0, chuva_critica_mm=50.0, mare_minima_m=0.5)


def clima(vento_ms: float = 0.0, chuva_mm: float = 0.0) -> CondicaoClimatica:
    return CondicaoClimatica(vento_ms=vento_ms, chuva_mm=chuva_mm, limites=LIMITES)


def mare(altura_m: float = 1.0, profundidade_canal_m: float = 13.5) -> JanelaDeMare:
    return JanelaDeMare(
        altura_m=altura_m, profundidade_canal_m=profundidade_canal_m, limites=LIMITES
    )


def test_evento_de_risco_e_abstrato() -> None:
    with pytest.raises(TypeError):
        EventoDeRisco()  # type: ignore[abstract]


@pytest.mark.parametrize(
    ("vento_ms", "nivel"),
    [
        (5.0, NivelDeImpacto.BAIXO),
        (5.1, NivelDeImpacto.MEDIO),
        (14.9, NivelDeImpacto.MEDIO),
        (15.0, NivelDeImpacto.ALTO),
    ],
)
def test_nivel_do_vento_respeita_o_limite_do_porto(vento_ms: float, nivel: NivelDeImpacto) -> None:
    assert clima(vento_ms=vento_ms).nivel == nivel


@pytest.mark.parametrize(
    ("chuva_mm", "nivel"),
    [
        (2.5, NivelDeImpacto.BAIXO),
        (2.6, NivelDeImpacto.MEDIO),
        (49.9, NivelDeImpacto.MEDIO),
        (50.0, NivelDeImpacto.ALTO),
    ],
)
def test_nivel_da_chuva_respeita_o_limite_do_porto(chuva_mm: float, nivel: NivelDeImpacto) -> None:
    assert clima(chuva_mm=chuva_mm).nivel == nivel


def test_clima_usa_o_pior_entre_vento_e_chuva() -> None:
    assert clima(vento_ms=2.0, chuva_mm=60.0).nivel == NivelDeImpacto.ALTO


def test_clima_so_bloqueia_a_partir_do_nivel_alto() -> None:
    assert not clima(vento_ms=14.9).bloqueia(escala())
    assert clima(vento_ms=15.0).bloqueia(escala())


@pytest.mark.parametrize(
    ("altura_m", "nivel"),
    [
        (0.4, NivelDeImpacto.ALTO),
        (0.5, NivelDeImpacto.MEDIO),
        (0.6, NivelDeImpacto.MEDIO),
        (0.7, NivelDeImpacto.BAIXO),
    ],
)
def test_nivel_da_mare(altura_m: float, nivel: NivelDeImpacto) -> None:
    assert mare(altura_m=altura_m).nivel == nivel


def test_mare_bloqueia_pela_folga_sob_a_quilha() -> None:
    fundo = escala(calado_m=13.5)

    assert mare(altura_m=0.2).bloqueia(fundo)
    assert not mare(altura_m=1.5).bloqueia(fundo)


def test_mare_baixa_e_so_um_alerta_quando_ha_folga() -> None:
    baixa = mare(altura_m=0.2)

    assert baixa.nivel == NivelDeImpacto.ALTO
    assert not baixa.bloqueia(escala(calado_m=10.0))


def test_profundidade_disponivel_soma_canal_e_mare() -> None:
    assert mare(altura_m=1.0).profundidade_disponivel_m == pytest.approx(14.5)


def test_calado_maximo_e_o_limite_do_bloqueio() -> None:
    janela = mare(altura_m=1.0)
    limite = janela.calado_maximo_m
    assert limite == pytest.approx(14.5 / 1.1)
    assert not janela.bloqueia(escala(calado_m=limite - 0.01))
    assert janela.bloqueia(escala(calado_m=limite + 0.01))


def test_status_normal() -> None:
    assert CondicoesDoPorto(clima(), mare()).status(escala()) == StatusDeRisco.NORMAL


def test_status_atencao_quando_ha_alerta_sem_bloqueio() -> None:
    condicoes = CondicoesDoPorto(clima(vento_ms=8.0), mare())

    assert condicoes.status(escala()) == StatusDeRisco.ATENCAO


def test_status_risco_alto_quando_algum_evento_bloqueia() -> None:
    ventania = clima(vento_ms=20.0)

    condicoes = CondicoesDoPorto(ventania, mare())

    assert condicoes.status(escala()) == StatusDeRisco.RISCO_ALTO
    assert condicoes.bloqueios(escala()) == [ventania]


@pytest.mark.parametrize(
    "condicoes",
    [
        CondicoesDoPorto(clima=None, mare=None),
        CondicoesDoPorto(clima=clima(), mare=None),
        CondicoesDoPorto(clima=None, mare=mare()),
    ],
)
def test_sem_dados_o_risco_nao_e_dado_como_normal(condicoes: CondicoesDoPorto) -> None:
    assert condicoes.status(escala()) == StatusDeRisco.NAO_AVALIADO


def test_bloqueio_conhecido_prevalece_sobre_dado_ausente() -> None:
    condicoes = CondicoesDoPorto(clima=clima(vento_ms=20.0), mare=None)

    assert condicoes.status(escala()) == StatusDeRisco.RISCO_ALTO
