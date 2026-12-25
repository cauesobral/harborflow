from fastapi.testclient import TestClient
from pymongo.database import Database

from app.banco import Documento
from tests.operacao import SANTOS, atracar, ha, incluir

SIMULACAO = f"{SANTOS}/plano/simulacao"
CONTRATO = {"estadia_h": 6, "demurrage_por_dia": 24000}


def test_simula_sem_gravar(
    operador: TestClient, pronto: Database[Documento], bercos: list[str]
) -> None:
    atracado = incluir(operador, "Atracado")
    atracar(operador, atracado, bercos[0])
    incluir(operador, "Da fila")
    antes = list(pronto["escalas"].find())

    simulacao = operador.get(
        SIMULACAO, params={"escala_id": atracado, "atraso_h": 6, **CONTRATO}
    ).json()

    mantido = simulacao["mantido"]
    assert simulacao["nova_chegada"] is None
    assert simulacao["ajustado"] is None  # só há um berço para granel
    assert (mantido["outros_atrasados"], mantido["atraso_total_h"]) == (1, 12)
    # Os dois já passariam da estadia sem o atraso, então as 6 horas de cada um custam inteiras
    assert mantido["demurrage"] == 12_000
    assert [(i["navio"], i["berco_depois"], i["atraso_h"]) for i in mantido["impactos"]] == [
        ("Atracado", "B2", 6),
        ("Da fila", "B2", 6),
    ]
    assert mantido["plano"]["bercos"][0]["ocupacoes"][0]["atracado"] is True
    assert list(pronto["escalas"].find()) == antes


def test_navio_esperado_ganha_nova_chegada(operador: TestClient, bercos: list[str]) -> None:
    esperado = incluir(operador, "Esperado", chegou_em=None, chegada_prevista=ha(-48))

    consulta = {"escala_id": esperado, "atraso_h": 12}
    simulacao = operador.get(SIMULACAO, params=consulta).json()

    [impacto] = simulacao["mantido"]["impactos"]
    assert impacto["entrada_depois"] == simulacao["nova_chegada"]
    assert impacto["demurrage"] is None
    assert simulacao["mantido"]["demurrage"] is None


def test_recusa_pedidos_invalidos(operador: TestClient, bercos: list[str]) -> None:
    longo = {"nome": "Longo", "comprimento_m": 301, "capacidade": 9000}
    sem_berco = incluir(operador, navio=longo)

    for campos, status in [
        ({"atraso_h": 6}, 409),
        ({"atraso_h": 0}, 422),
        ({"atraso_h": 6, "estadia_h": 72}, 422),
    ]:
        resposta = operador.get(SIMULACAO, params={"escala_id": sem_berco, **campos})
        assert resposta.status_code == status, campos


def test_visitante_pode_simular(
    visitante: TestClient, pronto: Database[Documento], bercos: list[str]
) -> None:
    consulta = {"escala_id": "0" * 24, "atraso_h": 6}

    # Chega à regra de negócio, em vez de ser barrado pelo perfil
    assert visitante.get(SIMULACAO, params=consulta).status_code == 409
