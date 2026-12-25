from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pymongo.database import Database

from app.banco import Documento
from app.dominio.anuncio import Anuncio, Lote
from app.dominio.escala import TipoCarga
from app.integracoes.listas_de_navios import ListaIndisponivel
from app.main import app
from tests.operacao import SANTOS, TODAS_AS_ANUENCIAS, atracar, ha, incluir, registrar

Importar = Callable[..., list[Documento]]
AGORA = datetime.now(UTC).replace(second=0, microsecond=0)
IMO = "9074729"
AURORA = Anuncio(
    chaves=("613042026",),
    imo=IMO,
    nome="AURORA",
    comprimento_m=229.0,
    calado_m=12.0,
    chegada_prevista=AGORA + timedelta(days=2),
    lotes=(Lote("Milho a granel", TipoCarga.GRANEL_SOLIDO, 65000.0, "a"),),
    bandeira="LIBERIANA",
)


class ListaFalsa:
    def __init__(self) -> None:
        self.anuncios = [AURORA]
        self.fora_do_ar = False
        self.consultas = 0

    def buscar(self, agora: datetime) -> list[Anuncio]:
        self.consultas += 1
        if self.fora_do_ar:
            raise ListaIndisponivel("HTTP 503")
        return self.anuncios


@pytest.fixture
def lista(cliente: TestClient) -> ListaFalsa:
    lista = ListaFalsa()
    app.state.listas = {"santos": lista, "paranagua": lista}
    return lista


@pytest.fixture
def importar(operador: TestClient, lista: ListaFalsa, pronto: Database[Documento]) -> Importar:
    """Importa os anúncios como se já fosse hora e devolve os navios esperados."""

    def importar(*anuncios: Anuncio) -> list[Documento]:
        lista.anuncios = list(anuncios)
        pronto["importacoes"].update_many({}, {"$set": {"proxima_em": AGORA - timedelta(days=1)}})
        estado = operador.post(f"{SANTOS}/importacao").json()
        assert estado["importou"], estado
        return esperados(operador)

    return importar


def esperados(cliente: TestClient) -> list[Documento]:
    return cliente.get(f"{SANTOS}/escalas", params={"situacao": "ESPERADA"}).json()


def alterar(cliente: TestClient, escala: Documento, **campos: Any) -> Documento:
    resposta = cliente.patch(f"{SANTOS}/escalas/{escala['id']}", json=campos)
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


def test_navio_novo_e_cadastrado(importar: Importar, pronto: Database[Documento]) -> None:
    [escala] = importar(AURORA)

    assert escala["navio"]["nome"] == "AURORA"
    assert escala["carga"]["volume"] == 65000
    assert datetime.fromisoformat(escala["chegada_prevista"]) == AURORA.chegada_prevista
    assert escala["anuencias"] == []
    assert escala["a_completar"]
    assert escala["anuncio"]["mercadorias"] == "Milho a granel"
    assert not any(escala["anuncio"]["diferencas"].values())
    cadastro = pronto["navios"].find_one({"_id": IMO})
    assert (cadastro["comprimento_m"], cadastro["bandeira"]) == (229, "LIBERIANA")


def test_navio_conhecido_so_traz_a_viagem(operador: TestClient, importar: Importar) -> None:
    dados = {"nome": "Aurora", "comprimento_m": 230.0, "capacidade": 80000.0, "imo": IMO}
    incluir(operador, navio=dados, chegou_em=ha(24 * 30))

    [escala] = importar(AURORA)

    assert {campo: escala["navio"][campo] for campo in dados} == dados
    assert not escala["a_completar"]


def test_outro_porto_completa_o_navio(importar: Importar, pronto: Database[Documento]) -> None:
    importar(AURORA)

    # Paranaguá informa o porte; Santos, não
    [escala] = importar(replace(AURORA, capacidade=80000.0))

    assert escala["navio"]["capacidade"] == 80000
    assert pronto["navios"].count_documents({}) == 1


def test_importar_de_novo_atualiza_a_mesma_escala(
    importar: Importar,
) -> None:
    [antes] = importar(AURORA)

    adiado = replace(AURORA, chegada_prevista=AURORA.chegada_prevista + timedelta(days=20))
    [depois] = importar(adiado)

    assert depois["id"] == antes["id"]
    assert datetime.fromisoformat(depois["chegada_prevista"]) == adiado.chegada_prevista


def test_o_que_o_operador_alterou_prevalece(operador: TestClient, importar: Importar) -> None:
    [escala] = importar(AURORA)
    alterar(operador, escala, calado_m=11.0)

    lotes = (Lote("Milho a granel", TipoCarga.GRANEL_SOLIDO, 70000.0, "a"),)
    [escala] = importar(replace(AURORA, calado_m=12.5, lotes=lotes))

    assert escala["calado_m"] == 11
    assert escala["carga"]["volume"] == 70000  # nisto ninguém mexeu
    assert escala["anuncio"]["diferencas"] == {
        "calado_m": 12.5,
        "carga": None,
        "chegada_prevista": None,
    }

    # O porto passou a informar o mesmo: volta a segui-lo
    importar(replace(AURORA, calado_m=11.0))
    [escala] = importar(replace(AURORA, calado_m=11.3))
    assert escala["calado_m"] == 11.3


def test_navio_incluido_a_mao_nao_e_duplicado(
    operador: TestClient,
    importar: Importar,
) -> None:
    dados = {"nome": "Aurora", "comprimento_m": 230.0, "capacidade": 80000.0, "imo": IMO}
    previsao = (AURORA.chegada_prevista + timedelta(days=1)).isoformat()
    incluir(operador, navio=dados, chegou_em=None, chegada_prevista=previsao)

    [escala] = importar(AURORA)

    assert datetime.fromisoformat(escala["chegada_prevista"]).isoformat() == previsao
    assert escala["anuncio"]["diferencas"]["chegada_prevista"]


def test_depois_da_chegada_a_importacao_nao_mexe(
    operador: TestClient,
    importar: Importar,
) -> None:
    [escala] = importar(AURORA)
    assert registrar(operador, escala["id"], "CHEGADA").status_code == 200

    assert importar(replace(AURORA, calado_m=9.0)) == []

    [na_fila] = operador.get(f"{SANTOS}/escalas").json()
    assert na_fila["calado_m"] == 12
    assert not any(na_fila["anuncio"]["diferencas"].values())


def test_escala_cancelada_nao_volta(operador: TestClient, importar: Importar) -> None:
    [escala] = importar(AURORA)
    alterar(operador, escala, situacao="CANCELADA")

    assert importar(AURORA) == []


def test_navio_a_completar_nao_atraca(
    operador: TestClient, importar: Importar, bercos: list[str]
) -> None:
    [escala] = importar(AURORA)
    alterar(operador, escala, anuencias=TODAS_AS_ANUENCIAS)
    registrar(operador, escala["id"], "CHEGADA")

    assert operador.get(f"{SANTOS}/painel").json()["sugestao"] is None
    assert atracar(operador, escala["id"], bercos[0]) == 409

    alterar(operador, escala, navio={**escala["navio"], "capacidade": 80000})
    assert atracar(operador, escala["id"], bercos[0]) == 201


def test_so_entram_as_chegadas_proximas(importar: Importar) -> None:
    def em(dias: float) -> Anuncio:
        return replace(AURORA, chegada_prevista=AGORA + timedelta(days=dias))

    assert importar(em(8)) == []
    assert importar(em(-2)) == []
    assert len(importar(em(6))) == 1


def test_anunciado_que_nunca_chegou_sai_da_lista(
    operador: TestClient, importar: Importar, pronto: Database[Documento]
) -> None:
    outro = replace(AURORA, chaves=("2",), imo="9441350", nome="BOREAL")
    [_, boreal] = importar(AURORA, outro)
    alterar(operador, boreal, anuencias=["ANVISA"])
    passado = AGORA - timedelta(days=3)
    pronto["escalas"].update_many(
        {}, {"$set": {"chegada_prevista": passado, "importacao.recebido.chegada_prevista": passado}}
    )

    restantes = importar()

    # Em BOREAL, alguém já trabalhou
    assert [escala["navio"]["nome"] for escala in restantes] == ["BOREAL"]


def test_consulta_o_porto_uma_vez_por_hora(operador: TestClient, lista: ListaFalsa) -> None:
    primeira = operador.post(f"{SANTOS}/importacao").json()
    segunda = operador.post(f"{SANTOS}/importacao").json()

    assert lista.consultas == 1
    assert (primeira["importou"], segunda["importou"]) == (True, False)
    assert segunda["atualizada_em"]


def test_lista_fora_do_ar_mantem_os_navios(
    operador: TestClient, lista: ListaFalsa, pronto: Database[Documento]
) -> None:
    antes = operador.post(f"{SANTOS}/importacao").json()
    pronto["importacoes"].update_one({}, {"$set": {"proxima_em": AGORA - timedelta(hours=1)}})
    lista.fora_do_ar = True

    depois = operador.post(f"{SANTOS}/importacao").json()

    assert depois == {**antes, "importou": False, "falhou": True}
    assert len(esperados(operador)) == 1
    # Só tenta de novo depois da espera
    operador.post(f"{SANTOS}/importacao")
    assert lista.consultas == 2


def test_porto_sem_lista(admin: TestClient) -> None:
    estado = admin.post("/api/v1/portos/paranagua/importacao").json()

    assert (estado["disponivel"], estado["falhou"]) == (False, False)


def test_visitante_tambem_mantem_a_lista_em_dia(visitante: TestClient, lista: ListaFalsa) -> None:
    assert visitante.post(f"{SANTOS}/importacao").json()["importou"]


def test_operador_nao_importa_em_outro_porto(operador: TestClient, lista: ListaFalsa) -> None:
    assert operador.post("/api/v1/portos/paranagua/importacao").status_code == 403


def test_nova_previsao_do_porto_vira_alerta(operador: TestClient, importar: Importar) -> None:
    amanha = AGORA + timedelta(days=1)
    importar(replace(AURORA, chegada_prevista=amanha))
    [escala] = importar(replace(AURORA, chegada_prevista=amanha + timedelta(hours=8)))

    [alerta] = operador.get(f"{SANTOS}/alertas").json()["chegadas"]
    assert (alerta["navio"], alerta["aplicada"]) == ("AURORA", True)
    assert datetime.fromisoformat(alerta["de"]) == amanha

    # O operador escolhe outra data, e o porto passa a informar algo bem diferente dela
    alterar(operador, escala, chegada_prevista=(amanha + timedelta(hours=2)).isoformat())
    [alerta] = operador.get(f"{SANTOS}/alertas").json()["chegadas"]
    assert not alerta["aplicada"]
    assert datetime.fromisoformat(alerta["para"]) == amanha + timedelta(hours=8)
