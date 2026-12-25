from dataclasses import FrozenInstanceError, replace

import pytest

from app.dominio.berco import Berco
from app.dominio.escala import Anuente, Carga, TipoCarga
from tests.dominio.fabricas import escala


@pytest.mark.parametrize(
    ("tipo", "volume", "horas"),
    [
        (TipoCarga.GRANEL_SOLIDO, 4000.0, 2.0),
        (TipoCarga.GRANEL_LIQUIDO, 4500.0, 1.5),
        (TipoCarga.CONTEINERES, 600.0, 10.0),
    ],
)
def test_tempo_estimado_de_operacao(tipo: TipoCarga, volume: float, horas: float) -> None:
    assert escala(tipo=tipo, volume=volume).tempo_estimado_h == horas


def test_sem_a_carga_nao_ha_tempo_a_estimar() -> None:
    sem_carga = replace(escala(), carga=Carga(None, None, "", ""))
    with pytest.raises(ValueError, match="sem a carga"):
        _ = sem_carga.tempo_estimado_h


def test_escala_e_imutavel() -> None:
    with pytest.raises(FrozenInstanceError):
        escala().calado_m = 10.0  # type: ignore[misc]


def berco(
    *, ocupado: bool = False, em_manutencao: bool = False, calado_max_m: float | None = None
) -> Berco:
    return Berco(
        identificador="B1",
        comprimento_max_m=300.0,
        tipos_carga=frozenset({TipoCarga.GRANEL_SOLIDO}),
        calado_max_m=calado_max_m,
        ocupado=ocupado,
        em_manutencao=em_manutencao,
    )


def test_berco_aceita_navio_do_comprimento_maximo() -> None:
    assert berco().aceita(escala(comprimento_m=300.0))


def test_berco_recusa_navio_mais_longo() -> None:
    assert not berco().aceita(escala(comprimento_m=300.1))


def test_berco_recusa_carga_incompativel() -> None:
    assert not berco().aceita(escala(tipo=TipoCarga.GRANEL_LIQUIDO))


def test_berco_ocupado_ainda_comporta_o_navio() -> None:
    assert berco(ocupado=True).comporta(escala())
    assert not berco(ocupado=True).comporta(escala(comprimento_m=300.1))


def test_berco_ocupado_ou_em_manutencao_nao_aceita_navio() -> None:
    assert not berco(ocupado=True).aceita(escala())
    assert not berco(em_manutencao=True).aceita(escala())


def test_calado_do_berco_nao_conta_com_a_mare() -> None:
    assert berco(calado_max_m=12.0).aceita(escala(calado_m=12.0))
    assert not berco(calado_max_m=12.0).comporta(escala(calado_m=12.1))


def test_anuencias_pendentes() -> None:
    assert escala().anuencias_pendentes == []
    assert escala(anuencias=set(Anuente) - {Anuente.ANVISA}).anuencias_pendentes == [Anuente.ANVISA]
