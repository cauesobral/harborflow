from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from pymongo.database import Database

from app.banco import Documento
from app.integracoes.open_meteo import OpenMeteo, PrevisaoIndisponivel
from tests.conftest import OpenMeteoFalsa, entrar
from tests.test_operacao import SANTOS, atracar, incluir

AGORA = datetime.now(UTC)


@pytest.fixture
def porto(pronto: Database[Documento]) -> Documento:
    return pronto["portos"].find_one({"_id": "santos"})


@pytest.fixture
def berco(pronto: Database[Documento]) -> str:
    resultado = pronto["bercos"].insert_one(
        {
            "porto_id": "santos",
            "identificador": "B1",
            "comprimento_max_m": 300.0,
            "tipos_carga": ["GRANEL_SOLIDO"],
            "em_manutencao": False,
        }
    )
    return str(resultado.inserted_id)


def test_painel_mostra_clima_e_mare(cliente: TestClient, open_meteo: OpenMeteoFalsa) -> None:
    open_meteo.vento_ms, open_meteo.mare_m = 3.0, 0.5
    entrar(cliente, "marina")
    incluir(cliente)

    painel = cliente.get(f"{SANTOS}/painel").json()

    assert (painel["clima"]["vento_ms"], painel["clima"]["nivel"]) == (3.0, "BAIXO")
    # 0,5 m acima do nível médio, que em Santos fica 0,78 m acima do nível de redução
    assert painel["mare"]["altura_m"] == 1.28
    assert painel["mare"]["profundidade_disponivel_m"] == pytest.approx(16.28)
    assert painel["mare"]["calado_maximo_m"] == pytest.approx(14.8)
    assert painel["fila"][0]["risco"] == "NORMAL"


def test_mare_baixa_impede_atracar(
    cliente: TestClient, open_meteo: OpenMeteoFalsa, berco: str
) -> None:
    open_meteo.vento_ms, open_meteo.mare_m = 3.0, -0.5
    entrar(cliente, "marina")
    fundo = incluir(cliente, "Fundo", calado_m=14.0)
    raso = incluir(cliente, "Raso", calado_m=10.0)

    painel = cliente.get(f"{SANTOS}/painel").json()
    assert painel["fila"][0]["bloqueios"] == ["MARE"]
    assert painel["fila"][0]["risco"] == "RISCO_ALTO"
    assert painel["sugestao"]["escala_id"] == raso
    recusa = cliente.post(f"{SANTOS}/atracacoes", json={"escala_id": fundo, "berco_id": berco})
    assert recusa.status_code == 409
    assert "maré" in recusa.json()["detail"]
    assert atracar(cliente, raso, berco) == 201


def test_vento_acima_do_limite_do_porto_impede_atracar(
    cliente: TestClient, open_meteo: OpenMeteoFalsa, pronto: Database[Documento], berco: str
) -> None:
    open_meteo.vento_ms, open_meteo.mare_m = 10.0, 0.5
    entrar(cliente, "marina")
    escala = incluir(cliente)
    assert cliente.get(f"{SANTOS}/fila").json()[0]["risco"] == "ATENCAO"

    pronto["portos"].update_one({"_id": "santos"}, {"$set": {"limites.vento_critico_ms": 9.0}})

    assert cliente.get(f"{SANTOS}/fila").json()[0]["bloqueios"] == ["CLIMA"]
    assert cliente.get(f"{SANTOS}/painel").json()["sugestao"] is None
    assert atracar(cliente, escala, berco) == 409


def test_sem_previsao_o_risco_nao_e_avaliado(
    cliente: TestClient, open_meteo: OpenMeteoFalsa, berco: str
) -> None:
    open_meteo.mare_m = 0.5
    entrar(cliente, "marina")
    escala = incluir(cliente)

    painel = cliente.get(f"{SANTOS}/painel").json()

    assert painel["clima"] is None
    assert painel["mare"] is not None
    assert painel["fila"][0]["risco"] == "NAO_AVALIADO"
    assert painel["sugestao"]["escala_id"] == escala


def test_previsao_vale_uma_hora(
    pronto: Database[Documento], porto: Documento, open_meteo: OpenMeteoFalsa
) -> None:
    open_meteo.vento_ms, open_meteo.mare_m = 3.0, 0.5

    # Uma instância nova, como em outro processo, aproveita o que está no banco
    for _ in range(2):
        clima, _mare = open_meteo.servico(pronto).obter(porto, AGORA)
        assert clima["vento_ms"] == 3.0
    assert open_meteo.consultas == 2  # uma de clima e uma de maré
    assert pronto["previsoes"].count_documents({}) == 25

    open_meteo.vento_ms = 8.0
    clima, _mare = open_meteo.servico(pronto).obter(porto, AGORA + timedelta(hours=1))
    assert clima["vento_ms"] == 8.0
    assert pronto["previsoes"].count_documents({}) == 25


def test_falha_usa_a_previsao_recente_e_espera_para_tentar(
    pronto: Database[Documento], porto: Documento, open_meteo: OpenMeteoFalsa
) -> None:
    servico = open_meteo.servico(pronto)
    open_meteo.vento_ms, open_meteo.mare_m = 3.0, 0.5
    servico.obter(porto, AGORA)
    open_meteo.vento_ms = open_meteo.mare_m = None

    depois = AGORA + timedelta(hours=2)
    for _ in range(3):
        clima, mare = servico.obter(porto, depois)
        assert clima["obtido_em"] < depois - timedelta(hours=1)
        assert mare is not None
    assert open_meteo.consultas == 4
    servico.obter(porto, depois + timedelta(minutes=6))
    assert open_meteo.consultas == 6

    assert servico.obter(porto, AGORA + timedelta(hours=7)) == (None, None)


def test_pedidos_simultaneos_fazem_uma_consulta(
    pronto: Database[Documento], porto: Documento, open_meteo: OpenMeteoFalsa
) -> None:
    open_meteo.vento_ms, open_meteo.mare_m = 3.0, 0.5
    servico = open_meteo.servico(pronto)

    with ThreadPoolExecutor(10) as executor:
        resultados = list(executor.map(lambda _: servico.obter(porto, AGORA), range(10)))

    assert open_meteo.consultas == 2
    assert all(clima and mare for clima, mare in resultados)


@pytest.mark.parametrize(
    "corpo",
    [
        {},
        [],
        {"hourly": {"time": [0]}},
        {"hourly": {"time": [0, 3600], "sea_level_height_msl": [1.0]}},
        {"hourly": {"time": [0], "sea_level_height_msl": ["alta"]}},
    ],
)
def test_resposta_inesperada_vira_indisponivel(corpo: Any) -> None:
    transporte = httpx2.MockTransport(lambda _: httpx2.Response(200, json=corpo))

    with pytest.raises(PrevisaoIndisponivel):
        OpenMeteo(httpx2.Client(transport=transporte)).mare(0, 0)


def test_rede_fora_do_ar_e_horas_sem_dado() -> None:
    def cair(_: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectTimeout("lento")

    with pytest.raises(PrevisaoIndisponivel):
        OpenMeteo(httpx2.Client(transport=httpx2.MockTransport(cair))).clima(0, 0)

    corpo = {"hourly": {"time": [0, 3600], "sea_level_height_msl": [None, 1.0]}}
    transporte = httpx2.MockTransport(lambda _: httpx2.Response(200, json=corpo))
    horas = OpenMeteo(httpx2.Client(transport=transporte)).mare(0, 0)
    assert horas == {datetime.fromtimestamp(3600, UTC): {"altura_m": 1.0}}
