from datetime import UTC, date, datetime
from io import BytesIO
from typing import Any

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pymongo.database import Database

from app.banco import Documento
from app.dependencias import processa_na_api
from app.main import app
from app.servicos import relatorios as modulo
from tests.conftest import FilaFalsa, entrar
from tests.operacao import SANTOS, atracar, ha, incluir, registrar

PERIODO = {"de": "2026-01-01", "ate": "2026-12-31"}
RELATORIOS = "/api/v1/relatorios"


@pytest.fixture
def fila(cliente: TestClient) -> Any:
    """Liga os relatórios, consumidos pela API como na Vercel."""
    app.state.fila = fila = FilaFalsa()
    app.dependency_overrides[processa_na_api] = lambda: True
    yield fila
    app.dependency_overrides.clear()


def pedir(cliente: TestClient, **periodo: str) -> str:
    resposta = cliente.post(f"{SANTOS}/relatorios", json={**PERIODO, **periodo})
    assert resposta.status_code == 202, resposta.text
    assert resposta.json()["situacao"] == "NA_FILA"
    return resposta.json()["id"]


def processar(cliente: TestClient) -> Documento:
    """Consome a fila e devolve o relatório mais novo."""
    assert cliente.post(f"{RELATORIOS}/processar").status_code == 204
    return cliente.get(RELATORIOS).json()["relatorios"][0]


def linhas(cliente: TestClient, relatorio_id: str, aba: str) -> list[tuple[Any, ...]]:
    resposta = cliente.get(f"{RELATORIOS}/{relatorio_id}/arquivo")
    assert resposta.status_code == 200
    return list(load_workbook(BytesIO(resposta.content))[aba].iter_rows(values_only=True))


def textos(planilha: list[tuple[Any, ...]]) -> str:
    return "\n".join(valor for linha in planilha for valor in linha if isinstance(valor, str))


def chegada(pronto: Database[Documento], nome: str, em: datetime) -> None:
    pronto["escalas"].update_one({"navio.nome": nome}, {"$set": {"chegou_em": em}})


def test_do_pedido_ao_download(
    operador: TestClient, fila: FilaFalsa, bercos: list[str], pronto: Database[Documento]
) -> None:
    hoje = datetime.now(UTC).date()
    aurora = incluir(operador, "Aurora", chegou_em=ha(10))
    assert atracar(operador, aurora, bercos[0], ocorrido_em=ha(8)) == 201
    for evento, horas in {"INICIO_DA_OPERACAO": 7, "FIM_DA_OPERACAO": 3, "DESATRACACAO": 2}.items():
        assert registrar(operador, aurora, evento, ocorrido_em=ha(horas)).status_code == 200
    incluir(operador, '=HYPERLINK("http://exemplo.com")', chegou_em=ha(1))

    relatorio_id = pedir(operador, de="2026-01-01", ate=date(hoje.year + 1, 1, 1).isoformat())
    assert operador.get(f"{RELATORIOS}/{relatorio_id}/arquivo").status_code == 404
    relatorio = processar(operador)

    assert (relatorio["situacao"], relatorio["navios"], relatorio["visto"]) == ("PRONTO", 2, False)
    assert "arquivo" not in relatorio
    cabecalho, primeira, segunda = linhas(operador, relatorio_id, "Navios")
    aurora = dict(zip(cabecalho, primeira, strict=True))
    assert (aurora["Navio"], aurora["Status"], aurora["Berços"]) == ("Aurora", "Saiu", "B2")
    assert (aurora["Espera (h)"], aurora["Operação (h)"], aurora["Atracado (h)"]) == (2, 4, 6)
    assert isinstance(aurora["Saída"], datetime)
    assert segunda[0] == '=HYPERLINK("http://exemplo.com")'
    resumo = linhas(operador, relatorio_id, "Resumo")
    assert "Porto de Santos" in textos(resumo)
    rotulos = next(i for i, linha in enumerate(resumo) if "Já saíram" in linha)
    indicadores = dict(zip(resumo[rotulos], resumo[rotulos + 1], strict=True))
    assert (indicadores["Navios"], indicadores["Já saíram"], indicadores["Na fila"]) == (2, 1, 1)
    granel = next(linha for linha in resumo if "Granel sólido" in linha)
    assert [valor for valor in granel if valor is not None][1:] == [2, 1, 1, 4000]


@pytest.mark.parametrize(
    ("idioma", "abas", "navio", "situacao", "carga"),
    [
        ("en", ["Summary", "Vessels", "Arrivals"], "Vessel", "In queue", "Dry bulk"),
        ("es", ["Resumen", "Buques", "Llegadas"], "Buque", "En cola", "Granel sólido"),
        ("zh-CN", ["概要", "船舶", "到港"], "船舶", "排队中", "干散货"),
        ("ar", ["الملخص", "السفن", "الوصول"], "السفينة", "في الانتظار", "بضائع سائبة جافة"),
    ],
)
def test_planilha_sai_no_idioma_da_tela(
    operador: TestClient,
    fila: FilaFalsa,
    idioma: str,
    abas: list[str],
    navio: str,
    situacao: str,
    carga: str,
) -> None:
    incluir(operador, "Aurora")
    pedido = operador.post(
        f"{SANTOS}/relatorios",
        json={**PERIODO, "ate": "2100-12-31"},
        headers={"Accept-Language": idioma},
    )
    # Quem gera não sabe o idioma de quem pediu: ele vem na mensagem
    assert processar(operador)["situacao"] == "PRONTO"

    arquivo = operador.get(f"{RELATORIOS}/{pedido.json()['id']}/arquivo").content
    pasta = load_workbook(BytesIO(arquivo))
    assert pasta.sheetnames == abas
    assert all(bool(aba.sheet_view.rightToLeft) == (idioma == "ar") for aba in pasta)
    cabecalho, linha = pasta[abas[1]].iter_rows(values_only=True)
    assert cabecalho[0] == navio
    assert (linha[0], linha[2], linha[3]) == ("Aurora", situacao, carga)


def test_nome_de_navio_nunca_vira_formula(
    operador: TestClient, fila: FilaFalsa, pronto: Database[Documento]
) -> None:
    incluir(operador, "=1+1")
    relatorio_id = pedir(operador, ate="2100-12-31")
    processar(operador)

    arquivo = operador.get(f"{RELATORIOS}/{relatorio_id}/arquivo").content
    assert load_workbook(BytesIO(arquivo))["Navios"]["A2"].data_type != "f"


def test_periodo_vai_ate_o_fim_do_ultimo_dia_em_brasilia(
    operador: TestClient, fila: FilaFalsa, pronto: Database[Documento]
) -> None:
    for nome, em in {
        "Antes": datetime(2026, 1, 1, 2, 59, tzinfo=UTC),
        "Primeiro": datetime(2026, 1, 1, 3, 0, tzinfo=UTC),
        "Último": datetime(2026, 2, 1, 2, 59, tzinfo=UTC),
        "Depois": datetime(2026, 2, 1, 3, 0, tzinfo=UTC),
    }.items():
        incluir(operador, nome)
        chegada(pronto, nome, em)

    relatorio_id = pedir(operador, ate="2026-01-31")
    processar(operador)

    navios = [linha[0] for linha in linhas(operador, relatorio_id, "Navios")]
    assert navios == ["Navio", "Primeiro", "Último"]


def test_periodo_sem_navios_diz_que_faltam_dados(operador: TestClient, fila: FilaFalsa) -> None:
    relatorio_id = pedir(operador, ate="2026-01-01")
    assert processar(operador)["navios"] == 0
    resumo = linhas(operador, relatorio_id, "Resumo")
    assert "Sem dados deste período" in textos(resumo)
    assert not any(isinstance(valor, int | float) for linha in resumo for valor in linha)
    assert "Nenhum navio registrado" in textos(linhas(operador, relatorio_id, "Navios"))


def test_avisa_o_que_falta_nos_dados(
    operador: TestClient, fila: FilaFalsa, pronto: Database[Documento]
) -> None:
    for nome in ("Antigo", "Sem chegada"):
        incluir(operador, nome)
    chegada(pronto, "Antigo", datetime(2026, 3, 10, 12, tzinfo=UTC))
    importacao = {
        "chaves": ["1"],
        "recebido": {"carga": {"tipo": "GRANEL_SOLIDO", "volume": 4000.0}},
        "mercadorias": "Soja",
        "visto_desde": datetime(2026, 5, 1, 12, tzinfo=UTC),
    }
    pronto["escalas"].update_one(
        {"navio.nome": "Sem chegada"},
        {"$unset": {"chegou_em": ""}, "$set": {"importacao": importacao}},
    )

    relatorio_id = pedir(operador, ate="2026-05-31")
    assert processar(operador)["navios"] == 1

    resumo = textos(linhas(operador, relatorio_id, "Resumo"))
    assert "Dados incompletos" in resumo
    assert "começou em 01/05/2026" in resumo
    assert "1 navio esteve no porto neste período" in resumo
    chegadas = dict(linhas(operador, relatorio_id, "Chegadas")[1:])
    assert chegadas == {
        "jan/2026": "Sem registro",
        "fev/2026": "Sem registro",
        "mar/2026": 1,
        "abr/2026": "Sem registro",
        "mai/2026": 0,
    }


def test_o_que_o_porto_nao_publicou_vem_escrito(
    operador: TestClient, fila: FilaFalsa, bercos: list[str], pronto: Database[Documento]
) -> None:
    aurora = incluir(operador, "Aurora", chegou_em=ha(10))
    assert atracar(operador, aurora, bercos[0], ocorrido_em=ha(8)) == 201
    pronto["escalas"].update_one(
        {},
        {
            "$set": {
                "navio.comprimento_m": None,
                "atracacao.inicio": None,
                "atracacao.politica": None,
                "atracacao.operador_id": None,
            }
        },
    )

    relatorio_id = pedir(operador, ate="2100-12-31")
    processar(operador)

    cabecalho, linha = linhas(operador, relatorio_id, "Navios")
    navio = dict(zip(cabecalho, linha, strict=True))
    assert navio["Comprimento (m)"] == navio["Atracação"] == "Não informado"
    assert navio["Espera (h)"] == "Não informado"
    assert navio["Saída"] is None
    assert navio["Política"] == "Informado pelo porto"


def test_relatorio_e_so_de_quem_pediu(operador: TestClient, fila: FilaFalsa) -> None:
    relatorio_id = pedir(operador)
    processar(operador)

    entrar(operador, "admin")
    assert operador.get(RELATORIOS).json()["relatorios"] == []
    assert operador.get(f"{RELATORIOS}/{relatorio_id}/arquivo").status_code == 404
    operador.post(f"{RELATORIOS}/vistos", json={"ids": [relatorio_id]})
    entrar(operador, "marina")
    assert operador.get(RELATORIOS).json()["relatorios"][0]["visto"] is False


def test_so_o_que_terminou_pode_ser_visto(operador: TestClient, fila: FilaFalsa) -> None:
    relatorio_id = pedir(operador)
    vistos = {"ids": [relatorio_id]}
    assert operador.post(f"{RELATORIOS}/vistos", json=vistos).status_code == 204
    assert processar(operador)["visto"] is False
    operador.post(f"{RELATORIOS}/vistos", json=vistos)
    assert operador.get(RELATORIOS).json()["relatorios"][0]["visto"] is True


def test_mensagem_repetida_ou_estranha_e_ignorada(
    operador: TestClient, fila: FilaFalsa, pronto: Database[Documento]
) -> None:
    relatorio_id = pedir(operador)
    processar(operador)
    pedir(operador)
    fila.mensagens += [relatorio_id, "lixo", str(ObjectId())]
    processar(operador)

    assert fila.mensagens == []
    assert pronto["relatorios"].find_one({"_id": ObjectId(relatorio_id)})["tentativas"] == 1


def test_desiste_depois_de_tres_tentativas(
    operador: TestClient, fila: FilaFalsa, monkeypatch: pytest.MonkeyPatch
) -> None:
    tentativas = []

    def falhar(*args: Any) -> None:
        tentativas.append(args)
        raise RuntimeError

    monkeypatch.setattr(modulo, "montar_planilha", falhar)
    pedir(operador)
    relatorio = processar(operador)

    assert len(tentativas) == 3
    assert relatorio["situacao"] == "FALHOU"
    assert relatorio["motivo_da_falha"] == "Não foi possível gerar o relatório."


def test_processo_que_cai_sempre_nao_prende_a_fila(
    operador: TestClient, fila: FilaFalsa, pronto: Database[Documento]
) -> None:
    pedir(operador)
    pronto["relatorios"].update_one({}, {"$set": {"tentativas": 3, "situacao": "PROCESSANDO"}})
    assert processar(operador)["situacao"] == "FALHOU"


def test_arquivo_grande_demais(
    operador: TestClient, fila: FilaFalsa, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(modulo, "ARQUIVO_MAX", 10)
    pedir(operador)
    relatorio = processar(operador)
    assert relatorio["situacao"] == "FALHOU"
    assert "período menor" in relatorio["motivo_da_falha"]


def test_limite_de_pedidos_pendentes(operador: TestClient, fila: FilaFalsa) -> None:
    for _ in range(3):
        pedir(operador)
    assert operador.post(f"{SANTOS}/relatorios", json=PERIODO).status_code == 429
    processar(operador)
    pedir(operador)


def test_rabbitmq_fora_do_ar(operador: TestClient, fila: FilaFalsa) -> None:
    fila.fora_do_ar = True
    assert operador.post(f"{SANTOS}/relatorios", json=PERIODO).status_code == 503
    assert operador.get(RELATORIOS).json() == {"disponivel": True, "relatorios": []}

    fila.fora_do_ar = False
    pedir(operador)
    fila.fora_do_ar = True
    assert operador.post(f"{RELATORIOS}/processar").status_code == 503


def test_sem_rabbitmq_os_relatorios_ficam_desligados(operador: TestClient) -> None:
    assert operador.get(RELATORIOS).json() == {"disponivel": False, "relatorios": []}
    assert operador.post(f"{SANTOS}/relatorios", json=PERIODO).status_code == 503
    app.dependency_overrides[processa_na_api] = lambda: True
    assert operador.post(f"{RELATORIOS}/processar").status_code == 204
    app.dependency_overrides.clear()


def test_com_consumidores_ligados_a_api_nao_consome(operador: TestClient, fila: FilaFalsa) -> None:
    app.dependency_overrides.clear()
    relatorio_id = pedir(operador)
    assert processar(operador)["situacao"] == "NA_FILA"
    assert fila.mensagens == [relatorio_id]


def test_visitantes_pedem_e_nao_veem_os_relatorios_uns_dos_outros(
    visitante: TestClient, fila: FilaFalsa
) -> None:
    primeiro = pedir(visitante)
    assert processar(visitante)["situacao"] == "PRONTO"
    assert visitante.get(f"{RELATORIOS}/{primeiro}/arquivo").status_code == 200

    visitante.post("/api/v1/sessao/visitante")
    assert visitante.get(RELATORIOS).json()["relatorios"] == []
    assert visitante.get(f"{RELATORIOS}/{primeiro}/arquivo").status_code == 404


def test_limites_da_demonstracao(
    visitante: TestClient,
    fila: FilaFalsa,
    pronto: Database[Documento],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for _ in range(3):
        pedir(visitante)
        processar(visitante)
    por_visita = visitante.post(f"{SANTOS}/relatorios", json=PERIODO)
    assert por_visita.status_code == 429
    assert "cada visita" in por_visita.json()["detail"]

    monkeypatch.setattr(modulo, "PEDIDOS_DE_VISITANTES", 4)
    visitante.post("/api/v1/sessao/visitante")
    pedir(visitante)
    por_dia = visitante.post(f"{SANTOS}/relatorios", json=PERIODO)
    assert por_dia.status_code == 429
    assert "por dia" in por_dia.json()["detail"]
    assert pronto["relatorios"].count_documents({}) == 4

    entrar(visitante, "marina")
    pedir(visitante)


def test_quem_nao_espera_relatorio_nao_acorda_a_fila(
    visitante: TestClient, fila: FilaFalsa
) -> None:
    fila.fora_do_ar = True
    assert visitante.post(f"{RELATORIOS}/processar").status_code == 204


def test_perfil_de_consulta_nao_pede(
    operador: TestClient, fila: FilaFalsa, pronto: Database[Documento]
) -> None:
    pronto["usuarios"].update_one(
        {"nome_usuario": "marina"}, {"$set": {"perfil": "CONSULTA", "porto_id": None}}
    )
    assert operador.post(f"{SANTOS}/relatorios", json=PERIODO).status_code == 403
    assert operador.get(RELATORIOS).status_code == 200


@pytest.mark.parametrize(
    "periodo",
    [{"de": "2026-02-01", "ate": "2026-01-01"}, {"de": "ontem"}, {"ate": "9999-12-31"}],
)
def test_periodo_invalido(operador: TestClient, fila: FilaFalsa, periodo: Documento) -> None:
    resposta = operador.post(f"{SANTOS}/relatorios", json={**PERIODO, **periodo})
    assert resposta.status_code == 422


def test_relatorio_de_outro_porto_e_barrado(operador: TestClient, fila: FilaFalsa) -> None:
    assert operador.post("/api/v1/portos/paranagua/relatorios", json=PERIODO).status_code == 403
