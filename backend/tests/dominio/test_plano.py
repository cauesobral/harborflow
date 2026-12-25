from dataclasses import replace
from datetime import timedelta

import pytest

from app.dominio.berco import Berco
from app.dominio.escala import Escala, TipoCarga
from app.dominio.plano import MotivoSemBerco, SemBerco, planejar
from tests.dominio.fabricas import CHEGADA, escala

AGORA = CHEGADA + timedelta(hours=10)


def berco(nome: str, comprimento_max_m: float = 300.0, *, em_manutencao: bool = False) -> Berco:
    tipos = frozenset({TipoCarga.GRANEL_SOLIDO})
    return Berco(nome, comprimento_max_m, tipos, em_manutencao=em_manutencao, id=nome)


def planejado(*args: object) -> list[tuple[str, str, float, float]]:
    """Navio, berço, início e fim, em horas a partir de agora."""
    return [
        (
            o.escala.navio.nome,
            o.berco.identificador,
            (o.inicio - AGORA) / timedelta(hours=1),
            (o.fim - AGORA) / timedelta(hours=1),
        )
        for o in planejar(*args, AGORA).ocupacoes  # type: ignore[arg-type]
    ]


def test_cada_navio_vai_para_o_berco_que_o_atende_antes() -> None:
    # A 2.000 t por hora: 4, 1 e 1 horas de operação, com 2 horas entre um navio e outro
    navios = [escala("A", volume=8000), escala("B"), escala("C")]

    assert planejado(navios, [berco("B1"), berco("B2")], {}) == [
        ("A", "B1", 0, 4),
        ("B", "B2", 0, 1),
        ("C", "B2", 3, 4),
    ]


def test_espera_a_saida_de_quem_esta_atracado_e_a_chegada_do_navio() -> None:
    livre_em = {"B1": AGORA + timedelta(hours=5)}
    navios = [escala("A"), escala("Esperado", horas_depois=30)]

    assert planejado(navios, [berco("B1")], livre_em) == [
        ("A", "B1", 7, 8),
        ("Esperado", "B1", 20, 21),
    ]


def test_navio_sem_berco_em_uso_fica_fora_do_plano() -> None:
    longo, comum = escala("Longo", comprimento_m=350), escala("Comum")
    bercos = [berco("Curto"), berco("Parado", 400, em_manutencao=True)]

    plano = planejar([longo, comum], bercos, {}, AGORA)

    assert plano.sem_berco == [SemBerco(longo, MotivoSemBerco.FORA_DE_USO)]
    assert [o.escala for o in plano.ocupacoes] == [comum]


@pytest.mark.parametrize(
    ("navio", "motivo"),
    [
        (escala(tipo=TipoCarga.CONTEINERES), MotivoSemBerco.CARGA),
        (escala(comprimento_m=301), MotivoSemBerco.COMPRIMENTO),
        (escala(calado_m=12.1), MotivoSemBerco.CALADO),
        (
            replace(escala(), navio=replace(escala().navio, comprimento_m=None)),
            MotivoSemBerco.COMPRIMENTO_NAO_INFORMADO,
        ),
        (replace(escala(), calado_m=None), MotivoSemBerco.CALADO_NAO_INFORMADO),
    ],
)
def test_diz_por_que_o_navio_ficou_sem_berco(navio: Escala, motivo: MotivoSemBerco) -> None:
    raso = replace(berco("B1"), calado_max_m=12.0)

    assert planejar([navio], [raso], {}, AGORA).sem_berco == [SemBerco(navio, motivo)]
