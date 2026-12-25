from datetime import date

import pytest

from app.dominio.escala import Carga, SituacaoDaEscala, TipoCarga
from app.dominio.movimentacao import Tempos
from app.dominio.relatorio import Cobertura, Media, Resumo


def test_media_ignora_etapas_sem_registro() -> None:
    media = Media()
    assert media.valor is None

    for valor in (2.0, None, 4.0):
        media.incluir(valor)

    assert media.valor == 3.0


def test_volume_e_estadia_so_contam_quem_ja_saiu() -> None:
    resumo = Resumo()
    carga = Carga(TipoCarga.CONTEINERES, 100, "Santos", "Roterdã")
    resumo.incluir(SituacaoDaEscala.CONCLUIDA, carga, Tempos(1, 1, 4, 1))
    # Atracado, mas ainda sem sair: a espera terminou, e a estadia não
    resumo.incluir(SituacaoDaEscala.ATRACADA, carga, Tempos(3, 1))

    assert resumo.navios == 2
    assert resumo.navios_por_carga[TipoCarga.CONTEINERES] == 2
    assert resumo.volume_por_carga[TipoCarga.CONTEINERES] == 100
    assert resumo.espera_para_atracar_h.valor == 2
    assert (resumo.atracado_h.valor, resumo.estadia_h.valor) == (6, 7)


@pytest.mark.parametrize(
    ("de", "ate", "falta"),
    [
        (date(2026, 2, 1), date(2026, 3, 31), False),  # só o histórico
        (date(2026, 12, 24), date(2026, 12, 31), False),  # só o acompanhamento
        (date(2025, 12, 31), date(2026, 1, 5), True),
        (date(2026, 9, 1), date(2026, 10, 1), True),
        (date(2026, 9, 1), date(2026, 12, 31), True),  # as pontas cobertas e um vão no meio
    ],
)
def test_cobertura_encontra_dias_sem_acompanhamento(de: date, ate: date, falta: bool) -> None:
    cobertura = Cobertura(date(2026, 12, 24), date(2026, 1, 1), date(2026, 9, 30))
    assert cobertura.falta_em(de, ate) is falta


def test_sem_nenhuma_leitura_nao_se_sabe_a_cobertura() -> None:
    assert not Cobertura().falta_em(date(2026, 1, 1), date(2026, 12, 31))
