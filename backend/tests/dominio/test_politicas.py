import pytest

from app.dominio.berco import Berco
from app.dominio.escala import Escala, TipoCarga
from app.dominio.politicas import (
    POLITICAS,
    NomeDaPolitica,
    PorMare,
    PorOrdemDeChegada,
    PorPrioridadeDeCarga,
)
from app.dominio.risco import CondicoesDoPorto, JanelaDeMare, LimitesDeAlerta
from tests.dominio.fabricas import escala

GRANELEIRO = escala("G", calado_m=11.2, tipo=TipoCarga.GRANEL_SOLIDO, horas_depois=0)
PETROLEIRO = escala("P", calado_m=13.8, tipo=TipoCarga.GRANEL_LIQUIDO, horas_depois=1)
CONTEINEIRO = escala("C", calado_m=12.5, tipo=TipoCarga.CONTEINERES, horas_depois=2)
FILA = [CONTEINEIRO, GRANELEIRO, PETROLEIRO]

SEM_DADOS = CondicoesDoPorto(clima=None, mare=None)
# Com 13,7 m de água, só o graneleiro (calado de 11,2 m) mantém 10% de folga
MARE_BAIXA = CondicoesDoPorto(
    clima=None,
    mare=JanelaDeMare(
        altura_m=0.2,
        profundidade_canal_m=13.5,
        limites=LimitesDeAlerta(vento_critico_ms=15.0, chuva_critica_mm=50.0, mare_minima_m=0.5),
    ),
)


def berco(identificador: str, *tipos: TipoCarga, ocupado: bool = False) -> Berco:
    return Berco(
        identificador=identificador,
        comprimento_max_m=320.0,
        tipos_carga=frozenset(tipos),
        ocupado=ocupado,
    )


def nomes(escalas: list[Escala]) -> list[str]:
    return [e.navio.nome for e in escalas]


def test_ordem_de_chegada() -> None:
    assert nomes(PorOrdemDeChegada().ordenar(FILA, SEM_DADOS)) == ["G", "P", "C"]


def test_prioridade_de_carga() -> None:
    assert nomes(PorPrioridadeDeCarga().ordenar(FILA, SEM_DADOS)) == ["P", "G", "C"]


def test_prioridade_de_carga_desempata_pela_chegada() -> None:
    depois = escala("depois", horas_depois=5)
    antes = escala("antes", horas_depois=1)

    assert nomes(PorPrioridadeDeCarga().ordenar([depois, antes], SEM_DADOS)) == ["antes", "depois"]


def test_mare_deixa_bloqueados_para_o_fim() -> None:
    assert nomes(PorMare().ordenar(FILA, MARE_BAIXA)) == ["G", "P", "C"]


def test_mare_sem_dados_prioriza_o_maior_calado() -> None:
    assert nomes(PorMare().ordenar(FILA, SEM_DADOS)) == ["P", "C", "G"]


def test_ordenar_nao_altera_a_fila_original() -> None:
    PorPrioridadeDeCarga().ordenar(FILA, SEM_DADOS)

    assert nomes(FILA) == ["C", "G", "P"]


def test_sugestao_pula_navio_bloqueado() -> None:
    b1 = berco("B1", TipoCarga.GRANEL_SOLIDO, TipoCarga.GRANEL_LIQUIDO)

    assert PorPrioridadeDeCarga().sugerir(FILA, [b1], MARE_BAIXA) == (GRANELEIRO, b1)


def test_sugestao_usa_o_primeiro_berco_compativel_e_livre() -> None:
    ocupado = berco("B1", TipoCarga.GRANEL_LIQUIDO, ocupado=True)
    incompativel = berco("B2", TipoCarga.GRANEL_SOLIDO)
    livre = berco("B3", TipoCarga.GRANEL_LIQUIDO)

    sugestao = PorPrioridadeDeCarga().sugerir(
        [PETROLEIRO], [ocupado, incompativel, livre], SEM_DADOS
    )

    assert sugestao == (PETROLEIRO, livre)


def test_sem_berco_ou_sem_fila_nao_ha_sugestao() -> None:
    b1 = berco("B1", TipoCarga.GRANEL_SOLIDO)

    assert PorOrdemDeChegada().sugerir(FILA, [], SEM_DADOS) is None
    assert PorOrdemDeChegada().sugerir([], [b1], SEM_DADOS) is None


@pytest.mark.parametrize("nome", NomeDaPolitica)
def test_toda_politica_esta_registrada(nome: NomeDaPolitica) -> None:
    assert POLITICAS[nome].nome == nome
