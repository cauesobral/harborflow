from app.dominio.escala import Carga, SituacaoDaEscala, TipoCarga
from app.dominio.movimentacao import Tempos
from app.dominio.relatorio import Media, Resumo


def test_media_ignora_etapas_sem_registro() -> None:
    media = Media()
    assert media.valor is None

    for valor in (2.0, None, 4.0):
        media.incluir(valor)

    assert media.valor == 3.0


def test_resumo_so_soma_o_volume_de_quem_ja_saiu() -> None:
    resumo = Resumo()
    carga = Carga(TipoCarga.CONTEINERES, 100, "Santos", "Roterdã")
    resumo.incluir(SituacaoDaEscala.CONCLUIDA, carga, Tempos(1, 1, 4, 1))
    resumo.incluir(SituacaoDaEscala.NA_FILA, carga, Tempos())

    assert resumo.navios == 2
    assert resumo.navios_por_carga[TipoCarga.CONTEINERES] == 2
    assert resumo.volume_por_carga[TipoCarga.CONTEINERES] == 100
    assert (resumo.atracado_h.valor, resumo.estadia_h.valor) == (6, 7)
