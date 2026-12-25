from dataclasses import replace

from app.dominio.berco import Berco
from app.dominio.escala import Escala, TipoCarga
from app.dominio.impedimentos import Impedimento, explicar, impedimentos
from app.dominio.risco import CondicaoClimatica, CondicoesDoPorto, JanelaDeMare, LimitesDeAlerta
from tests.dominio.fabricas import escala

LIMITES = LimitesDeAlerta(vento_critico_ms=15.0, chuva_critica_mm=0.5, mare_minima_m=0.5)
CALMO = CondicoesDoPorto(clima=None, mare=None)
GRANEL = frozenset({TipoCarga.GRANEL_SOLIDO})
LIVRE = Berco("Livre", 300.0, GRANEL, calado_max_m=13.0)
OCUPADO = Berco("Ocupado", 400.0, GRANEL, ocupado=True)


def sem_medidas(nome: str) -> Escala:
    navio = escala(nome)
    return replace(
        navio, calado_m=None, navio=replace(navio.navio, comprimento_m=None, capacidade=None)
    )


def test_quem_pode_atracar_nao_tem_impedimento() -> None:
    assert impedimentos(escala(), [LIVRE], CALMO) == ()


def test_lista_tudo_o_que_falta_e_nao_so_o_primeiro_motivo() -> None:
    temporal = CondicoesDoPorto(
        clima=CondicaoClimatica(vento_ms=20, chuva_mm=0, limites=LIMITES),
        mare=JanelaDeMare(altura_m=0, profundidade_canal_m=12.5, limites=LIMITES),
    )

    assert impedimentos(escala(anuencias=[]), [OCUPADO], temporal) == (
        Impedimento.ANUENCIAS,
        Impedimento.VENTO,
        Impedimento.MARE,
        Impedimento.SEM_BERCO_LIVRE,
    )


def test_medida_que_falta_nao_quer_dizer_que_o_navio_nao_cabe() -> None:
    assert impedimentos(sem_medidas("A"), [LIVRE], CALMO) == (
        Impedimento.CAPACIDADE,
        Impedimento.COMPRIMENTO,
        Impedimento.CALADO,
    )
    assert impedimentos(escala(comprimento_m=350), [LIVRE], CALMO) == (
        Impedimento.SEM_BERCO_COMPATIVEL,
    )


def test_mais_perto_e_quem_tem_menos_a_resolver() -> None:
    longo = escala("Longo", comprimento_m=450)
    primeiro, segundo = escala("Primeiro", anuencias=[]), escala("Segundo", anuencias=[])

    explicacao = explicar([longo, sem_medidas("Sem"), primeiro, segundo], [LIVRE, OCUPADO], CALMO)

    assert explicacao.navios == {
        Impedimento.SEM_BERCO_COMPATIVEL: 1,
        Impedimento.ANUENCIAS: 2,
        Impedimento.CAPACIDADE: 1,
        Impedimento.COMPRIMENTO: 1,
        Impedimento.CALADO: 1,
    }
    assert explicacao.mais_perto is not None
    assert explicacao.mais_perto.escala == primeiro
    assert explicacao.mais_perto.berco == LIVRE


def test_se_ninguem_cabe_no_porto_nao_ha_mais_perto() -> None:
    assert explicar([escala(comprimento_m=450)], [LIVRE], CALMO).mais_perto is None


def test_o_berco_so_aparece_se_ja_se_sabe_que_serve() -> None:
    explicacao = explicar([sem_medidas("A")], [LIVRE], CALMO)

    assert explicacao.mais_perto is not None
    assert explicacao.mais_perto.berco is None
