from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pymongo.database import Database

from app.banco import Documento
from app.dominio.anuncio import Anuncio, Leitura, Lote
from app.dominio.escala import SituacaoDaEscala, TipoCarga
from app.dominio.relatorio import Resumo
from app.integracoes.listas_de_navios import ListaIndisponivel
from app.main import app
from app.mensagens import Tradutor
from app.servicos.planilha.navios import _linha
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
        self.sem_carga: dict[str, str] = {}
        self.fora_do_ar = False
        self.consultas = 0

    def buscar(self, agora: datetime) -> Leitura:
        self.consultas += 1
        if self.fora_do_ar:
            raise ListaIndisponivel("HTTP 503")
        return Leitura(self.anuncios, self.sem_carga)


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


NA_FILA = replace(
    AURORA,
    situacao=SituacaoDaEscala.NA_FILA,
    chegada_prevista=None,
    chegou_em=AGORA - timedelta(hours=20),
)
NO_BERCO = replace(
    AURORA,
    situacao=SituacaoDaEscala.ATRACADA,
    chegada_prevista=None,
    calado_m=None,
    berco="B2",
    atracou_em=AGORA - timedelta(hours=10),
)
SAIU = replace(
    NO_BERCO,
    situacao=SituacaoDaEscala.CONCLUIDA,
    atracou_em=None,
    saiu_em=AGORA - timedelta(hours=1),
)


def painel(cliente: TestClient) -> Documento:
    return cliente.get(f"{SANTOS}/painel").json()


def no_berco(cliente: TestClient, identificador: str = "B2") -> Documento:
    return next(b for b in painel(cliente)["bercos"] if b["identificador"] == identificador)


def historico(cliente: TestClient) -> list[Documento]:
    return cliente.get(f"{SANTOS}/historico").json()["escalas"]


def instante(texto: str) -> datetime:
    return datetime.fromisoformat(texto)


def test_o_navio_avanca_com_as_listas(
    operador: TestClient, importar: Importar, bercos: list[str]
) -> None:
    [esperada] = importar(AURORA)

    assert importar(NA_FILA) == []
    [na_fila] = painel(operador)["fila"]
    assert na_fila["id"] == esperada["id"]
    assert instante(na_fila["chegou_em"]) == NA_FILA.chegou_em
    assert na_fila["registros"][0]["informado_pelo_porto"]

    importar(NO_BERCO)
    atracada = no_berco(operador)["escala"]
    assert atracada["id"] == esperada["id"]
    assert instante(atracada["atracacao"]["inicio"]) == NO_BERCO.atracou_em
    assert atracada["atracacao"]["operador_id"] is None
    # O que uma lista não traz continua como a outra informou
    assert atracada["calado_m"] == 12
    assert atracada["tempos"]["espera_para_atracar_h"] == 10

    importar(SAIU)
    [concluida] = historico(operador)
    assert concluida["situacao"] == "CONCLUIDA"
    assert instante(concluida["atracacao"]["fim"]) == SAIU.saiu_em
    assert concluida["tempos"]["atracado_h"] == 9
    assert concluida["tempos"]["espera_para_operar_h"] is None  # a operação não foi informada
    assert no_berco(operador)["escala"] is None


def test_atracado_sem_medidas_nem_horarios(
    operador: TestClient, importar: Importar, bercos: list[str]
) -> None:
    so_o_nome = replace(NO_BERCO, chaves=(), imo=None, comprimento_m=None, atracou_em=None)
    importar(so_o_nome)
    importar(so_o_nome)

    escala = no_berco(operador)["escala"]
    assert (escala["navio"]["comprimento_m"], escala["calado_m"]) == (None, None)
    assert (escala["chegou_em"], escala["atracacao"]["inicio"]) == (None, None)
    assert escala["registros"] == []
    assert escala["proximos_eventos"] == [
        "INICIO_DA_OPERACAO",
        "MUDANCA_DE_BERCO",
        "DESATRACACAO",
    ]
    [navio] = historico(operador)
    assert navio["id"] == escala["id"]
    plano = operador.get(f"{SANTOS}/plano").json()
    [ocupacao] = next(b for b in plano["bercos"] if b["identificador"] == "B2")["ocupacoes"]
    assert (ocupacao["inicio"], ocupacao["atracado"]) == (None, True)
    # A página dos atracados passa a dizer quem é
    importar(NO_BERCO)
    assert no_berco(operador)["escala"]["navio"]["imo"] == IMO
    assert len(historico(operador)) == 1


def test_quem_some_dos_atracados_saiu(
    operador: TestClient, importar: Importar, bercos: list[str]
) -> None:
    importar(NO_BERCO)
    outro = replace(NO_BERCO, chaves=("2",), imo="9441350", nome="BOREAL")

    importar(outro)  # já ocupa o berço que o primeiro deixou

    assert no_berco(operador)["escala"]["navio"]["nome"] == "BOREAL"
    aurora = next(e for e in historico(operador) if e["navio"]["nome"] == "AURORA")
    assert (aurora["situacao"], aurora["atracacao"]["fim"]) == ("CONCLUIDA", None)

    importar(outro, SAIU)
    aurora = next(e for e in historico(operador) if e["navio"]["nome"] == "AURORA")
    assert instante(aurora["atracacao"]["fim"]) == SAIU.saiu_em


def test_atracado_que_volta_a_lista_nao_tinha_saido(
    operador: TestClient, importar: Importar, bercos: list[str]
) -> None:
    importar(NO_BERCO)
    importar()

    importar(NO_BERCO)

    assert no_berco(operador)["escala"]["situacao"] == "ATRACADA"
    assert len(historico(operador)) == 1


def test_mudanca_de_berco_e_volta_ao_fundeio(
    operador: TestClient, importar: Importar, bercos: list[str]
) -> None:
    importar(NO_BERCO)
    mudou_em = AGORA - timedelta(hours=4)
    importar(replace(NO_BERCO, berco="B10", atracou_em=mudou_em))

    escala = no_berco(operador, "B10")["escala"]
    [anterior] = escala["atracacoes_anteriores"]
    assert (anterior["berco_identificador"], instante(anterior["fim"])) == ("B2", mudou_em)

    saiu_em = AGORA - timedelta(hours=2)
    importar(replace(NA_FILA, berco="B10", atracou_em=mudou_em, saiu_em=saiu_em))

    [na_fila] = painel(operador)["fila"]
    assert na_fila["id"] == escala["id"]
    assert na_fila["atracacao"] is None
    assert instante(na_fila["atracacoes_anteriores"][-1]["fim"]) == saiu_em
    assert na_fila["proximos_eventos"] == ["ATRACACAO", "PERDA_DA_VEZ"]


def test_navio_novo_que_espera_a_segunda_atracacao(
    operador: TestClient, importar: Importar, bercos: list[str]
) -> None:
    saiu_em = AGORA - timedelta(hours=2)
    importar(replace(NA_FILA, berco="B2", atracou_em=NO_BERCO.atracou_em, saiu_em=saiu_em))

    [na_fila] = painel(operador)["fila"]
    assert na_fila["atracacoes_anteriores"][0]["berco_identificador"] == "B2"
    # Dez horas até atracar e as duas em que voltou a esperar, que ainda não terminaram
    assert na_fila["tempos"]["espera_para_atracar_h"] == 10


def test_despachado_que_nunca_foi_visto_vai_para_o_historico(
    operador: TestClient, importar: Importar, bercos: list[str]
) -> None:
    importar(replace(SAIU, chegou_em=NA_FILA.chegou_em))

    [escala] = historico(operador)
    assert escala["atracacao"]["inicio"] is None
    assert escala["tempos"]["estadia_h"] == 19
    assert escala["tempos"]["atracado_h"] is None


def test_o_que_o_operador_registrou_nao_volta_atras(
    operador: TestClient, importar: Importar, bercos: list[str]
) -> None:
    importar(replace(NA_FILA, capacidade=80000.0))
    [escala] = painel(operador)["fila"]
    alterar(operador, escala, anuencias=TODAS_AS_ANUENCIAS)
    assert atracar(operador, escala["id"], bercos[0]) == 201

    importar(NA_FILA)
    importar()

    assert no_berco(operador)["escala"]["situacao"] == "ATRACADA"


def test_quem_some_da_fila_so_sai_depois_de_seis_horas(
    operador: TestClient, importar: Importar, pronto: Database[Documento]
) -> None:
    outro = replace(NA_FILA, chaves=("2",), imo="9441350", nome="BOREAL")
    importar(NA_FILA, outro)
    [aurora, _] = sorted(painel(operador)["fila"], key=lambda e: e["navio"]["nome"])
    alterar(operador, aurora, anuencias=["ANVISA"])

    importar()
    assert len(painel(operador)["fila"]) == 2

    ontem = AGORA - timedelta(hours=7)
    pronto["escalas"].update_many({}, {"$set": {"importacao.visto_em": ontem}})
    importar()
    # Em AURORA, alguém já trabalhou
    assert [e["navio"]["nome"] for e in painel(operador)["fila"]] == ["AURORA"]


def test_berco_desconhecido_e_cadastrado_sem_limites(
    operador: TestClient, importar: Importar
) -> None:
    importar(replace(NO_BERCO, berco="Novo 1"))

    berco = no_berco(operador, "Novo 1")
    assert (berco["comprimento_max_m"], berco["calado_max_m"]) == (None, None)
    assert berco["tipos_carga"] == ["GRANEL_SOLIDO"]
    assert berco["escala"]["navio"]["nome"] == "AURORA"


def test_berco_ocupado_por_navio_sem_carga(
    operador: TestClient, lista: ListaFalsa, importar: Importar, bercos: list[str]
) -> None:
    lista.sem_carga = {"B2": "MSC MUSICA", "Cais desconhecido": "TIC-TAC"}
    importar(replace(NA_FILA, capacidade=80000.0))
    [escala] = painel(operador)["fila"]
    alterar(operador, escala, anuencias=TODAS_AS_ANUENCIAS)

    assert no_berco(operador)["ocupado_por"] == "MSC MUSICA"
    assert painel(operador)["sugestao"] is None
    assert atracar(operador, escala["id"], bercos[0]) == 409
    assert operador.get(f"{SANTOS}/plano").json()["sem_berco"] == [
        {"escala_id": escala["id"], "navio": "AURORA", "motivo": "FORA_DE_USO"}
    ]

    lista.sem_carga = {}
    importar(NA_FILA)
    assert no_berco(operador)["ocupado_por"] is None
    assert painel(operador)["sugestao"]["navio"] == "AURORA"


def test_conteineres_de_santos_sao_estimados_ate_alguem_corrigir(
    operador: TestClient, importar: Importar, pronto: Database[Documento]
) -> None:
    lotes = (Lote("Contêineres cheios", TipoCarga.CONTEINERES, 700.0, "a"),)
    [escala] = importar(replace(AURORA, lotes=lotes))
    assert escala["volume_estimado"]
    na_fila = {**(pronto["escalas"].find_one({}) or {}), "situacao": "NA_FILA"}
    assert "unidades (estimado)" in _linha(na_fila, Resumo(), Tradutor())

    corrigida = alterar(operador, escala, carga={**escala["carga"], "volume": 720.0})

    assert not corrigida["volume_estimado"]
    assert corrigida["anuncio"]["diferencas"]["carga"]["volume_estimado"]


def test_so_a_quantidade_de_conteineres_e_estimada(importar: Importar) -> None:
    [escala] = importar(AURORA)

    assert not escala["volume_estimado"]
