from datetime import timedelta

import pytest

from app.dominio.escala import SituacaoDaEscala, imo_valido
from app.dominio.movimentacao import Evento, HorarioInvalido, LinhaDoTempo, Marco
from tests.dominio.fabricas import CHEGADA


def linha(*eventos: tuple[Evento, int]) -> LinhaDoTempo:
    return LinhaDoTempo([Marco(evento, CHEGADA + timedelta(hours=h)) for evento, h in eventos])


ATRACADO = linha((Evento.CHEGADA, 0), (Evento.ATRACACAO, 3))
AGORA = CHEGADA + timedelta(hours=10)


@pytest.mark.parametrize(
    ("ate", "situacao", "proximos"),
    [
        (0, SituacaoDaEscala.ESPERADA, (Evento.CHEGADA,)),
        (1, SituacaoDaEscala.NA_FILA, (Evento.ATRACACAO,)),
        (2, SituacaoDaEscala.ATRACADA, (Evento.INICIO_DA_OPERACAO, Evento.DESATRACACAO)),
        (3, SituacaoDaEscala.ATRACADA, (Evento.FIM_DA_OPERACAO,)),
        (4, SituacaoDaEscala.ATRACADA, (Evento.DESATRACACAO,)),
        (5, SituacaoDaEscala.CONCLUIDA, ()),
        (1, SituacaoDaEscala.CANCELADA, ()),
    ],
)
def test_proximos_eventos(ate: int, situacao: SituacaoDaEscala, proximos: tuple) -> None:
    completa = linha(*[(evento, i) for i, evento in enumerate(Evento)])

    assert LinhaDoTempo(completa.marcos[:ate]).proximos(situacao) == proximos


def test_horario_de_um_evento_novo() -> None:
    ATRACADO.conferir(CHEGADA + timedelta(hours=3), AGORA)
    ATRACADO.conferir(AGORA + timedelta(minutes=4), AGORA)
    for em in (CHEGADA + timedelta(hours=2), AGORA + timedelta(minutes=6)):
        with pytest.raises(HorarioInvalido):
            ATRACADO.conferir(em, AGORA)


def test_correcao_fica_entre_os_vizinhos() -> None:
    em = CHEGADA + timedelta(hours=2)
    assert ATRACADO.conferir_correcao(Evento.CHEGADA, em, AGORA) == CHEGADA
    with pytest.raises(HorarioInvalido):
        ATRACADO.conferir_correcao(Evento.CHEGADA, CHEGADA + timedelta(hours=4), AGORA)


def test_tempos_so_contam_etapas_terminadas() -> None:
    tempos = ATRACADO.tempos()

    assert tempos.espera_para_atracar_h == 3
    assert tempos.atracado_h is None
    assert tempos.estadia_h == 3


@pytest.mark.parametrize(
    ("imo", "valido"),
    [("9074729", True), ("9074728", False), ("907472", False), ("90747290", False), ("abc", False)],
)
def test_digito_do_imo(imo: str, valido: bool) -> None:
    assert imo_valido(imo) is valido
