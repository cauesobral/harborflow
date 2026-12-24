import pytest

from app.dominio.berco import Berco
from app.dominio.escala import Escala, TipoCarga, TipoDeAtracacao
from app.dominio.politicas import (
    POLITICAS,
    NomeDaPolitica,
    PorOrdemDeChegada,
    PorTipoDeAtracacao,
)
from app.dominio.risco import CondicoesDoPorto, JanelaDeMare, LimitesDeAlerta
from tests.dominio.fabricas import escala

GRANELEIRO = escala("G", calado_m=13.8, tipo=TipoCarga.GRANEL_SOLIDO, horas_depois=0)
PETROLEIRO = escala("P", calado_m=11.2, tipo=TipoCarga.GRANEL_LIQUIDO, horas_depois=1)
CONTEINEIRO = escala(
    "C",
    calado_m=12.0,
    tipo=TipoCarga.CONTEINERES,
    horas_depois=2,
    prioridade=TipoDeAtracacao.PREFERENCIAL,
)
FILA = [CONTEINEIRO, GRANELEIRO, PETROLEIRO]

SEM_DADOS = CondicoesDoPorto(clima=None, mare=None)
# Com 13,7 m de água, o graneleiro (calado de 13,8 m) não passa
MARE_BAIXA = CondicoesDoPorto(
    clima=None,
    mare=JanelaDeMare(
        altura_m=0.2,
        profundidade_canal_m=13.5,
        limites=LimitesDeAlerta(vento_critico_ms=15.0, chuva_critica_mm=0.5, mare_minima_m=0.5),
    ),
)


def berco(identificador: str, *tipos: TipoCarga, ocupado: bool = False) -> Berco:
    return Berco(
        identificador=identificador,
        comprimento_max_m=320.0,
        tipos_carga=frozenset(tipos or TipoCarga),
        ocupado=ocupado,
    )


def nomes(escalas: list[Escala]) -> list[str]:
    return [e.navio.nome for e in escalas]


def test_ordem_de_chegada_ignora_o_tipo_de_atracacao() -> None:
    assert nomes(PorOrdemDeChegada().ordenar(FILA)) == ["G", "P", "C"]


def test_tipo_de_atracacao_vem_antes_da_chegada() -> None:
    fila = [
        escala(tipo.value, prioridade=tipo, horas_depois=hora)
        for hora, tipo in enumerate(reversed(TipoDeAtracacao))
    ]

    assert nomes(PorTipoDeAtracacao().ordenar(fila)) == list(TipoDeAtracacao)


def test_mesmo_tipo_segue_a_chegada() -> None:
    assert nomes(PorTipoDeAtracacao().ordenar(FILA)) == ["C", "G", "P"]


def test_ordenar_nao_altera_a_fila_original() -> None:
    PorTipoDeAtracacao().ordenar(FILA)

    assert nomes(FILA) == ["C", "G", "P"]


def test_sugestao_pula_quem_nao_pode_atracar() -> None:
    b1 = berco("B1")
    sem_anuencias = escala("S", anuencias=[], horas_depois=-1)

    assert PorOrdemDeChegada().sugerir([sem_anuencias, *FILA], [b1], MARE_BAIXA) == (PETROLEIRO, b1)


def test_sugestao_usa_o_primeiro_berco_compativel_e_livre() -> None:
    ocupado = berco("B1", TipoCarga.GRANEL_LIQUIDO, ocupado=True)
    incompativel = berco("B2", TipoCarga.GRANEL_SOLIDO)
    livre = berco("B3", TipoCarga.GRANEL_LIQUIDO)

    sugestao = PorOrdemDeChegada().sugerir([PETROLEIRO], [ocupado, incompativel, livre], SEM_DADOS)

    assert sugestao == (PETROLEIRO, livre)


def test_sem_berco_ou_sem_fila_nao_ha_sugestao() -> None:
    assert PorOrdemDeChegada().sugerir(FILA, [], SEM_DADOS) is None
    assert PorOrdemDeChegada().sugerir([], [berco("B1")], SEM_DADOS) is None


def test_preteridos_sao_os_da_frente_que_poderiam_atracar_no_berco() -> None:
    politica = PorOrdemDeChegada()

    assert nomes(politica.preteridos(CONTEINEIRO, berco("B1"), FILA, SEM_DADOS)) == ["G", "P"]
    assert nomes(politica.preteridos(CONTEINEIRO, berco("B1"), FILA, MARE_BAIXA)) == ["P"]
    so_conteineres = berco("B2", TipoCarga.CONTEINERES)
    assert politica.preteridos(CONTEINEIRO, so_conteineres, FILA, SEM_DADOS) == []
    assert politica.preteridos(GRANELEIRO, berco("B1"), FILA, SEM_DADOS) == []


@pytest.mark.parametrize("nome", NomeDaPolitica)
def test_toda_politica_esta_registrada(nome: NomeDaPolitica) -> None:
    assert POLITICAS[nome].nome == nome


def test_le_os_nomes_antigos() -> None:
    assert NomeDaPolitica("PRIORIDADE_DE_CARGA") == NomeDaPolitica.TIPO_DE_ATRACACAO
    assert NomeDaPolitica("MARE") == NomeDaPolitica.ORDEM_DE_CHEGADA
