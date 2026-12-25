from datetime import timedelta

import pytest

from app.dominio.escala import SituacaoDaEscala, imo_valido
from app.dominio.movimentacao import Evento, HorarioInvalido, LinhaDoTempo, Marco
from tests.dominio.fabricas import CHEGADA


def linha(*eventos: tuple[Evento, int]) -> LinhaDoTempo:
    return LinhaDoTempo([Marco(evento, CHEGADA + timedelta(hours=h)) for evento, h in eventos])


ATRACADO = linha((Evento.CHEGADA, 0), (Evento.ATRACACAO, 3))
AGORA = CHEGADA + timedelta(hours=10)


NO_BERCO = {Evento.INICIO_DA_OPERACAO, Evento.MUDANCA_DE_BERCO, Evento.DESATRACACAO}


@pytest.mark.parametrize(
    ("ultimo", "situacao", "proximos"),
    [
        (Evento.CHEGADA, SituacaoDaEscala.ESPERADA, {Evento.CHEGADA}),
        (Evento.CHEGADA, SituacaoDaEscala.NA_FILA, {Evento.ATRACACAO, Evento.PERDA_DA_VEZ}),
        (Evento.PERDA_DA_VEZ, SituacaoDaEscala.NA_FILA, {Evento.ATRACACAO, Evento.PERDA_DA_VEZ}),
        (Evento.ATRACACAO, SituacaoDaEscala.ATRACADA, NO_BERCO),
        (Evento.MUDANCA_DE_BERCO, SituacaoDaEscala.ATRACADA, NO_BERCO),
        (
            Evento.INICIO_DA_OPERACAO,
            SituacaoDaEscala.ATRACADA,
            {Evento.FIM_DA_OPERACAO, Evento.PARADA},
        ),
        (Evento.PARADA, SituacaoDaEscala.ATRACADA, {Evento.RETOMADA}),
        (
            Evento.FIM_DA_OPERACAO,
            SituacaoDaEscala.ATRACADA,
            {Evento.DESATRACACAO, Evento.MUDANCA_DE_BERCO},
        ),
        (Evento.DESATRACACAO, SituacaoDaEscala.CONCLUIDA, set()),
        (Evento.CHEGADA, SituacaoDaEscala.CANCELADA, set()),
    ],
)
def test_proximos_eventos(ultimo: Evento, situacao: SituacaoDaEscala, proximos: set) -> None:
    assert set(linha((ultimo, 0)).proximos(situacao)) == proximos


def test_tempos_somam_paradas_e_mudancas_de_berco() -> None:
    tempos = linha(
        (Evento.CHEGADA, 0),
        (Evento.PERDA_DA_VEZ, 1),
        (Evento.ATRACACAO, 4),
        (Evento.MUDANCA_DE_BERCO, 5),
        (Evento.INICIO_DA_OPERACAO, 7),
        (Evento.PARADA, 8),
        (Evento.RETOMADA, 10),
        (Evento.FIM_DA_OPERACAO, 11),
    ).tempos()

    assert tempos.espera_para_atracar_h == 4
    assert tempos.espera_para_operar_h == 3
    assert tempos.operacao_h == 4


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


def test_sem_a_chegada_a_espera_entre_bercos_nao_vale_pela_total() -> None:
    eventos = [Evento.ATRACACAO, Evento.DESATRACACAO, Evento.ATRACACAO, Evento.DESATRACACAO]
    marcos = [Marco(e, CHEGADA + timedelta(hours=10 * i)) for i, e in enumerate(eventos)]

    assert LinhaDoTempo(marcos).tempos().espera_para_atracar_h is None
    com_chegada = [Marco(Evento.CHEGADA, CHEGADA - timedelta(hours=5)), *marcos]
    assert LinhaDoTempo(com_chegada).tempos().espera_para_atracar_h == 15


@pytest.mark.parametrize(
    ("imo", "valido"),
    [("9074729", True), ("9074728", False), ("907472", False), ("90747290", False), ("abc", False)],
)
def test_digito_do_imo(imo: str, valido: bool) -> None:
    assert imo_valido(imo) is valido
