from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from pymongo.database import Database

from app.banco import Documento
from app.dominio.situacao import Componente, Estado, estado_geral
from app.main import app
from app.repositorios.monitoramento import RepositorioDeMonitoramento
from app.repositorios.portos import RepositorioDePortos
from app.servicos.situacao import ServicoDeSituacao, Situacao
from tests.conftest import FilaFalsa, OpenMeteoFalsa, entrar
from tests.operacao import SANTOS, atracar, incluir

AGORA = datetime.now(UTC).replace(microsecond=0)
METRICAS = "/api/v1/metricas"
TOKEN = "token-usado-apenas-nos-testes"
AUTORIZADO = {"Authorization": f"Bearer {TOKEN}"}


def servico(
    banco: Database[Documento],
    open_meteo: OpenMeteoFalsa,
    fila: FilaFalsa | None = None,
    listas: tuple[str, ...] = (),
) -> ServicoDeSituacao:
    return ServicoDeSituacao(
        RepositorioDeMonitoramento(banco),
        RepositorioDePortos(banco),
        open_meteo.servico(banco),
        fila,
        dict.fromkeys(listas),
    )


def estados(situacao: Situacao) -> dict[Componente, Estado]:
    return {v.componente: v.estado for v in situacao.componentes}


@pytest.fixture
def no_ar(open_meteo: OpenMeteoFalsa) -> OpenMeteoFalsa:
    open_meteo.vento_ms, open_meteo.mare_m = 3.0, 0.5
    return open_meteo


@pytest.fixture
def com_token(
    cliente: TestClient, pronto: Database[Documento], no_ar: OpenMeteoFalsa
) -> TestClient:
    app.state.config.metricas_token = SecretStr(TOKEN)
    app.state.situacao = servico(pronto, no_ar)
    return cliente


def test_so_o_banco_deixa_o_sistema_fora_do_ar() -> None:
    bom = dict.fromkeys(Componente, Estado.OPERANDO)

    assert estado_geral(bom) == Estado.OPERANDO
    assert estado_geral(bom | {Componente.RELATORIOS: Estado.DESLIGADO}) == Estado.OPERANDO
    assert estado_geral(bom | {Componente.RELATORIOS: Estado.FORA_DO_AR}) == Estado.INSTAVEL
    assert estado_geral(bom | {Componente.BANCO: Estado.FORA_DO_AR}) == Estado.FORA_DO_AR


def test_tudo_operando(pronto: Database[Documento], no_ar: OpenMeteoFalsa) -> None:
    pronto["importacoes"].insert_one({"_id": "santos", "proxima_em": AGORA, "atualizada_em": AGORA})

    situacao = servico(pronto, no_ar, FilaFalsa(), ("santos",)).obter(AGORA)

    assert estados(situacao) == dict.fromkeys(Componente, Estado.OPERANDO)
    assert situacao.estado == Estado.OPERANDO
    assert [v.atualizado_em for v in situacao.componentes] == [None, AGORA, AGORA, None]


def test_falhas_de_fora_deixam_o_sistema_instavel(
    pronto: Database[Documento], open_meteo: OpenMeteoFalsa
) -> None:
    ontem = AGORA - timedelta(days=1)
    pronto["importacoes"].insert_one(
        {"_id": "santos", "proxima_em": AGORA, "atualizada_em": ontem, "falhou_em": AGORA}
    )
    fila = FilaFalsa()
    fila.fora_do_ar = True

    situacao = servico(pronto, open_meteo, fila, ("santos",)).obter(AGORA)

    assert situacao.estado == Estado.INSTAVEL
    assert estados(situacao) == {
        Componente.BANCO: Estado.OPERANDO,
        Componente.PREVISAO: Estado.FORA_DO_AR,
        Componente.NAVIOS_ANUNCIADOS: Estado.INSTAVEL,
        Componente.RELATORIOS: Estado.FORA_DO_AR,
    }
    assert situacao.componentes[2].atualizado_em == ontem


def test_previsao_antiga_ou_pela_metade_e_instavel(
    pronto: Database[Documento], no_ar: OpenMeteoFalsa
) -> None:
    situacoes = servico(pronto, no_ar)
    situacoes.obter(AGORA)
    no_ar.vento_ms = no_ar.mare_m = None

    antiga = situacoes.obter(AGORA + timedelta(hours=2))
    assert estados(antiga)[Componente.PREVISAO] == Estado.INSTAVEL
    assert antiga.componentes[1].atualizado_em == AGORA

    pronto["previsoes"].delete_many({})
    no_ar.vento_ms = 3.0
    metade = servico(pronto, no_ar).obter(AGORA)
    assert estados(metade)[Componente.PREVISAO] == Estado.INSTAVEL


def test_sem_dados_nada_e_dado_como_bom(
    banco: Database[Documento], open_meteo: OpenMeteoFalsa
) -> None:
    situacao = servico(banco, open_meteo, listas=("santos",)).obter(AGORA)

    assert estados(situacao) == {
        Componente.BANCO: Estado.OPERANDO,
        Componente.PREVISAO: Estado.NAO_VERIFICADO,
        Componente.NAVIOS_ANUNCIADOS: Estado.NAO_VERIFICADO,
        Componente.RELATORIOS: Estado.DESLIGADO,
    }


def test_confere_no_maximo_uma_vez_por_minuto(
    pronto: Database[Documento], no_ar: OpenMeteoFalsa
) -> None:
    fila = FilaFalsa()
    situacoes = servico(pronto, no_ar, fila)
    situacoes.obter(AGORA)
    fila.fora_do_ar = True

    assert situacoes.obter(AGORA + timedelta(seconds=30)).estado == Estado.OPERANDO
    assert situacoes.obter(AGORA + timedelta(minutes=1)).estado == Estado.INSTAVEL


def test_situacao_e_publica_mesmo_com_o_banco_fora_do_ar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MONGODB_URI", "mongodb://127.0.0.1:1")
    monkeypatch.setenv("MONGODB_TIMEOUT_MS", "200")
    monkeypatch.setenv("RABBITMQ_URL", "")
    monkeypatch.setenv("METRICAS_TOKEN", TOKEN)

    with TestClient(app) as cliente:
        resposta = cliente.get("/api/v1/situacao")
        metricas = cliente.get(METRICAS, headers=AUTORIZADO)

    assert resposta.status_code == 200
    assert resposta.json()["estado"] == "FORA_DO_AR"
    assert [c["estado"] for c in resposta.json()["componentes"]] == [
        "FORA_DO_AR",
        "NAO_VERIFICADO",
        "NAO_VERIFICADO",
        "DESLIGADO",
    ]
    assert 'harborflow_componente_estado{componente="BANCO"} 0.0' in metricas.text


def test_metricas_exigem_o_token(cliente: TestClient) -> None:
    app.state.config.metricas_token = None
    assert cliente.get(METRICAS, headers=AUTORIZADO).status_code == 404

    app.state.config.metricas_token = SecretStr(TOKEN)
    for cabecalhos in ({}, {"Authorization": "Bearer outro"}, {"Authorization": TOKEN}):
        assert cliente.get(METRICAS, headers=cabecalhos).status_code == 401


def test_metricas_do_porto(com_token: TestClient, bercos: list[str]) -> None:
    entrar(com_token, "marina")
    entrar(com_token, "marina", "senha errada")
    atracar(com_token, incluir(com_token, "Atracado"), bercos[0])
    incluir(com_token, "Na fila")

    texto = com_token.get(METRICAS, headers=AUTORIZADO).text

    for linha in (
        'harborflow_componente_estado{componente="PREVISAO"} 1.0',
        'harborflow_escalas{porto="santos",situacao="ATRACADA"} 1.0',
        'harborflow_escalas{porto="santos",situacao="NA_FILA"} 1.0',
        'harborflow_escalas{porto="paranagua",situacao="NA_FILA"} 0.0',
        'harborflow_bercos{estado="OCUPADO",porto="santos"} 1.0',
        'harborflow_bercos{estado="LIVRE",porto="santos"} 1.0',
        'harborflow_relatorios{situacao="FALHOU"} 0.0',
        'harborflow_acessos_24h{evento="LOGIN"} 1.0',
        'harborflow_acessos_24h{evento="FALHA"} 1.0',
    ):
        assert linha in texto.splitlines()
    assert "marina" not in texto
    assert 'componente="RELATORIOS"' not in texto  # desligado


def test_requisicoes_sao_medidas_pelo_modelo_da_rota(com_token: TestClient) -> None:
    entrar(com_token, "marina")
    com_token.get(f"{SANTOS}/painel")
    com_token.get("/api/v1/nao/existe")
    com_token.request("INVENTADO", "/api/v1/saude")

    texto = com_token.get(METRICAS, headers=AUTORIZADO).text

    contagem = "harborflow_http_duracao_seconds_count"
    painel = 'metodo="GET",rota="/portos/{porto_id}/painel",status="200"'
    assert f"{contagem}{{{painel}}}" in texto
    assert f'{contagem}{{metodo="GET",rota="desconhecida",status="404"}}' in texto
    assert 'metodo="OUTRO"' in texto
    assert "nao/existe" not in texto
    assert "INVENTADO" not in texto


def test_na_vercel_ficam_de_fora_as_metricas_da_memoria(com_token: TestClient) -> None:
    app.state.config.na_vercel = True

    texto = com_token.get(METRICAS, headers=AUTORIZADO).text

    assert "harborflow_escalas" in texto
    assert "harborflow_http" not in texto
    assert "process_" not in texto
