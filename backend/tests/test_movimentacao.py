from typing import Any

import pytest
from fastapi.testclient import TestClient
from pymongo.database import Database

from app.banco import Documento
from tests.operacao import SANTOS, atracar, ha, incluir, navio, registrar


def corrigir(cliente: TestClient, escala: str, evento: str, em: str) -> Any:
    corpo = {"ocorrido_em": em, "motivo": "Hora errada no rádio"}
    return cliente.patch(f"{SANTOS}/escalas/{escala}/eventos/{evento}", json=corpo)


def test_do_anuncio_a_saida_com_a_hora_real(operador: TestClient, bercos: list[str]) -> None:
    escala = incluir(operador, chegou_em=None, chegada_prevista=ha(-3))
    painel = operador.get(f"{SANTOS}/painel").json()
    assert [e["id"] for e in painel["esperadas"]] == [escala]
    assert painel["esperadas"][0]["proximos_eventos"] == ["CHEGADA"]
    assert painel["fila"] == []
    assert atracar(operador, escala, bercos[0]) == 409

    assert registrar(operador, escala, "CHEGADA", ocorrido_em=ha(10)).status_code == 200
    assert atracar(operador, escala, bercos[0], ocorrido_em=ha(8)) == 201
    for evento, horas in [
        ("INICIO_DA_OPERACAO", 7),
        ("FIM_DA_OPERACAO", 2),
        ("DESATRACACAO", 1),
    ]:
        resposta = registrar(operador, escala, evento, ocorrido_em=ha(horas))
        assert resposta.status_code == 200, resposta.text

    concluida = resposta.json()
    assert concluida["situacao"] == "CONCLUIDA"
    assert concluida["proximos_eventos"] == []
    assert concluida["tempos"] == pytest.approx(
        {
            "espera_para_atracar_h": 2,
            "espera_para_operar_h": 1,
            "operacao_h": 5,
            "espera_para_sair_h": 1,
            "atracado_h": 7,
            "estadia_h": 9,
        },
        abs=0.02,
    )
    assert len(concluida["registros"]) == 5


def test_evento_fora_de_hora_ou_de_ordem_e_recusado(
    operador: TestClient,
    bercos: list[str],
) -> None:
    escala = incluir(operador)

    assert registrar(operador, escala, "FIM_DA_OPERACAO").status_code == 409
    assert atracar(operador, escala, bercos[0], ocorrido_em=ha(6)) == 422
    assert atracar(operador, escala, bercos[0], ocorrido_em=ha(-1)) == 422
    assert atracar(operador, escala, bercos[0], ocorrido_em="2026-12-24T10:00:00") == 422
    assert registrar(operador, escala, "ATRACACAO").status_code == 422


def test_inclusao_exige_chegada_ou_previsao(operador: TestClient) -> None:
    corpo = navio(chegou_em=None)
    assert operador.post(f"{SANTOS}/escalas", json=corpo).status_code == 422
    corpo = navio(chegou_em=ha(-2))
    assert operador.post(f"{SANTOS}/escalas", json=corpo).status_code == 422


def test_numero_imo_e_conferido(operador: TestClient) -> None:
    dados = navio()["navio"]
    valido = incluir(operador, navio={**dados, "imo": "9074729"})
    invalido = operador.post(f"{SANTOS}/escalas", json=navio(navio={**dados, "imo": "9074728"}))

    assert operador.get(f"{SANTOS}/fila").json()[0]["id"] == valido
    assert invalido.status_code == 422


def test_correcao_guarda_o_horario_anterior(
    operador: TestClient,
    bercos: list[str],
) -> None:
    escala = incluir(operador)
    atracar(operador, escala, bercos[0], ocorrido_em=ha(3))

    assert corrigir(operador, escala, "CHEGADA", ha(2)).status_code == 422
    assert corrigir(operador, escala, "DESATRACACAO", ha(1)).status_code == 422
    corrigida = corrigir(operador, escala, "CHEGADA", ha(4)).json()

    registro = corrigida["registros"][-1]
    assert registro["evento"] == "CHEGADA"
    assert registro["corrige"] == corrigida["registros"][0]["ocorrido_em"]
    assert registro["ocorrido_em"] == corrigida["chegou_em"]
    assert registro["motivo"] == "Hora errada no rádio"


def test_dois_navios_nao_ocupam_o_berco_no_mesmo_periodo(
    operador: TestClient,
    bercos: list[str],
) -> None:
    primeiro, segundo = incluir(operador, "Primeiro"), incluir(operador, "Segundo")
    atracar(operador, primeiro, bercos[0], ocorrido_em=ha(4))
    registrar(operador, primeiro, "DESATRACACAO", ocorrido_em=ha(2))

    assert atracar(operador, segundo, bercos[0], ocorrido_em=ha(3)) == 409
    assert atracar(operador, segundo, bercos[0], ocorrido_em=ha(1)) == 201
    assert corrigir(operador, segundo, "ATRACACAO", ha(3)).status_code == 409
    assert corrigir(operador, primeiro, "DESATRACACAO", ha(0.5)).status_code == 409


def test_le_as_cargas_antigas_antes_da_atualizacao(
    operador: TestClient,
    pronto: Database[Documento],
) -> None:
    incluir(operador)
    pronto.command("collMod", "escalas", validator={})
    pronto["escalas"].update_one({}, {"$set": {"carga.tipo": "PETROLEO"}})

    assert operador.get(f"{SANTOS}/fila").json()[0]["carga"]["tipo"] == "GRANEL_LIQUIDO"


def mudar(cliente: TestClient, escala: str, berco: str, **campos: Any) -> Any:
    corpo = {"berco_id": berco, "motivo": "Troca de terminal", **campos}
    return cliente.post(f"{SANTOS}/escalas/{escala}/mudanca-de-berco", json=corpo)


@pytest.fixture
def dois_bercos(pronto: Database[Documento], bercos: list[str]) -> list[str]:
    """B2 e B10 aceitando granel sólido, com prancha mínima de 24.000 t por dia."""
    pronto["bercos"].update_many(
        {},
        {
            "$set": {
                "tipos_carga": ["GRANEL_SOLIDO"],
                "pranchas_minimas": {"GRANEL_SOLIDO": 24000},
            }
        },
    )
    return bercos


def test_parada_e_retomada(operador: TestClient, dois_bercos: list[str]) -> None:
    escala = incluir(operador, chegou_em=ha(20))
    atracar(operador, escala, dois_bercos[0], ocorrido_em=ha(10))
    registrar(operador, escala, "INICIO_DA_OPERACAO", ocorrido_em=ha(9))
    assert registrar(operador, escala, "PARADA", ocorrido_em=ha(8)).status_code == 422

    chuva = {"motivo_da_parada": "CHUVA", "ocorrido_em": ha(8)}
    parada = registrar(operador, escala, "PARADA", **chuva).json()
    assert parada["proximos_eventos"] == ["RETOMADA"]
    assert parada["registros"][-1]["motivo"] == "CHUVA"
    # 4.000 t a 24.000 t por dia são 4 horas; só 1 foi trabalhada antes da chuva
    assert not parada["produtividade"]["abaixo_da_minima"]
    assert registrar(operador, escala, "FIM_DA_OPERACAO").status_code == 409

    registrar(operador, escala, "RETOMADA", ocorrido_em=ha(6))
    assert corrigir(operador, escala, "PARADA", ha(9.5)).status_code == 422
    corrigida = corrigir(operador, escala, "PARADA", ha(7)).json()
    assert (
        corrigida["atracacao"]["paradas"][0]["inicio"] == corrigida["registros"][-1]["ocorrido_em"]
    )

    fim = registrar(operador, escala, "FIM_DA_OPERACAO", ocorrido_em=ha(4)).json()
    assert fim["tempos"]["operacao_h"] == pytest.approx(5, abs=0.02)
    # Cinco horas menos a de chuva: exatamente a mínima
    assert fim["produtividade"]["realizada_por_dia"] == pytest.approx(24000, rel=0.02)


def test_perder_a_vez_leva_ao_fim_da_fila(operador: TestClient) -> None:
    primeiro = incluir(operador, "Primeiro", chegou_em=ha(6))
    incluir(operador, "Segundo", chegou_em=ha(5))

    assert registrar(operador, primeiro, "PERDA_DA_VEZ").status_code == 422
    perda = registrar(operador, primeiro, "PERDA_DA_VEZ", motivo="Recusou o berço B2")
    assert perda.status_code == 200, perda.text

    fila = operador.get(f"{SANTOS}/fila").json()
    assert [e["navio"]["nome"] for e in fila] == ["Segundo", "Primeiro"]
    assert fila[1]["na_fila_desde"] > fila[1]["chegou_em"]


def test_mudanca_de_berco(operador: TestClient, admin: TestClient, dois_bercos: list[str]) -> None:
    b2, b10 = dois_bercos
    escala = incluir(operador, chegou_em=ha(20))
    assert mudar(operador, escala, b10).status_code == 409
    atracar(operador, escala, b2, ocorrido_em=ha(10))
    ocupado = next(b for b in operador.get(f"{SANTOS}/bercos").json() if b["escala"])
    assert ocupado["escala"]["bercos_livres"] == [b10]
    assert mudar(operador, escala, b2).status_code == 409

    mudada = mudar(operador, escala, b10, ocorrido_em=ha(8)).json()
    assert mudada["atracacao"]["berco_id"] == b10
    assert [a["berco_id"] for a in mudada["atracacoes_anteriores"]] == [b2]
    assert mudada["atracacoes_anteriores"][0]["fim"] == mudada["atracacao"]["inicio"]

    # A correção muda a saída de um berço e a entrada no outro
    corrigida = corrigir(operador, escala, "MUDANCA_DE_BERCO", ha(7)).json()
    assert corrigida["atracacoes_anteriores"][0]["fim"] == corrigida["atracacao"]["inicio"]
    assert corrigida["atracacao"]["inicio"] > mudada["atracacao"]["inicio"]

    # O B2 ficou ocupado até a mudança
    outro = incluir(operador, "Outro", chegou_em=ha(20))
    assert atracar(operador, outro, b2, ocorrido_em=ha(9)) == 409
    assert atracar(operador, outro, b2, ocorrido_em=ha(6)) == 201
    assert corrigir(operador, escala, "MUDANCA_DE_BERCO", ha(5)).status_code == 409
    registrar(operador, outro, "DESATRACACAO")
    pedido = f"{SANTOS}/bercos/{b2}"
    assert admin.delete(pedido).status_code == 409

    registrar(operador, escala, "INICIO_DA_OPERACAO", ocorrido_em=ha(4))
    assert mudar(operador, escala, b2).status_code == 409


def test_berco_renomeado_muda_de_nome_em_todas_as_telas(
    operador: TestClient, admin: TestClient, dois_bercos: list[str]
) -> None:
    b2, b10 = dois_bercos
    escala = incluir(operador, chegou_em=ha(20))
    atracar(operador, escala, b2, ocorrido_em=ha(10))
    mudar(operador, escala, b10, ocorrido_em=ha(8))
    for berco, nome in [(b2, "Norte"), (b10, "Sul")]:
        pedido = admin.patch(f"{SANTOS}/bercos/{berco}", json={"identificador": nome})
        assert pedido.status_code == 200

    ocupado = next(b for b in operador.get(f"{SANTOS}/painel").json()["bercos"] if b["escala"])
    assert ocupado["identificador"] == "Sul"
    assert ocupado["escala"]["atracacao"]["berco_identificador"] == "Sul"
    [no_historico] = operador.get(f"{SANTOS}/historico").json()["escalas"]
    assert no_historico["atracacao"]["berco_identificador"] == "Sul"
    assert no_historico["atracacoes_anteriores"][0]["berco_identificador"] == "Norte"


def test_manobra_registra_praticos_e_rebocadores(operador: TestClient, bercos: list[str]) -> None:
    dados = {**navio()["navio"], "arqueacao_bruta": 45000}
    escala = incluir(operador, navio=dados)
    minima = operador.get(f"{SANTOS}/fila").json()[0]["manobra_minima"]
    assert minima == {"praticos": 1, "rebocadores": 2}

    assert atracar(operador, escala, bercos[0], praticos=0) == 422
    assert atracar(operador, escala, bercos[0], **minima) == 201
    ocupado = operador.get(f"{SANTOS}/bercos").json()[0]["escala"]
    assert (ocupado["atracacao"]["praticos"], ocupado["atracacao"]["rebocadores"]) == (1, 2)


def test_plano_de_bercos(operador: TestClient, bercos: list[str]) -> None:
    atracado = incluir(operador, "Atracado")
    atracar(operador, atracado, bercos[0])
    incluir(operador, "Da fila")
    incluir(operador, "Esperado", chegou_em=None, chegada_prevista=ha(-48))
    longo = {"nome": "Longo", "comprimento_m": 301, "capacidade": 9000}
    longo_id = incluir(operador, navio=longo)

    plano = operador.get(f"{SANTOS}/plano").json()

    b2, b10 = plano["bercos"]
    assert [(o["navio"], o["atracado"]) for o in b2["ocupacoes"]] == [
        ("Atracado", True),
        ("Da fila", False),
        ("Esperado", False),
    ]
    assert b10["ocupacoes"] == []
    assert plano["sem_berco"] == [
        {"escala_id": longo_id, "navio": "Longo", "motivo": "COMPRIMENTO"}
    ]
