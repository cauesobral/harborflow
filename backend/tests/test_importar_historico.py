import csv
from datetime import UTC, date, datetime
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pymongo.database import Database
from pymongo.errors import WriteError

from app.banco import Documento
from app.dominio.relatorio import Cobertura
from app.servicos.conversao import chegada_informada
from app.servicos.planilha import montar_planilha
from scripts.importar_historico import importar, remover
from scripts.montar_historico import COLUNAS
from tests.operacao import SANTOS, atracar, ha, incluir

COMPLETA = {
    "porto": "santos",
    "duvs": "102026",
    "imo": "9321031",
    "navio": "GOOD PROSPECT",
    "chegou_em": "2026-01-10 08:00",
    "origem": "SINGAPURA",
    "destino": "PARANAGUA",
    "carga": "CONTEINERES",
    "volume": "427",
    "berco": "B2",
    "atracou_em": "2026-01-10 20:00",
    "operacao_inicio": "2026-01-10 21:00",
    "operacao_fim": "2026-01-11 09:00",
    "saiu_em": "2026-01-11 10:00",
}
SEM_CARGA = {
    "porto": "santos",
    "duvs": "202026 212026",
    "navio": "TENO",
    "chegou_em": "2026-05-02 10:00",
    "atracou_em": "2026-05-03 10:00",
}


@pytest.fixture
def pasta(tmp_path: Path) -> Path:
    gravar(tmp_path, COMPLETA, SEM_CARGA)
    return tmp_path


def gravar(pasta: Path, *linhas: dict[str, str]) -> None:
    with (pasta / "2026.csv").open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, COLUNAS)
        escritor.writeheader()
        escritor.writerows(linhas)


def historico(cliente: TestClient, **filtros: Any) -> dict[str, Documento]:
    resposta = cliente.get(f"{SANTOS}/historico", params=filtros)
    assert resposta.status_code == 200, resposta.text
    return {escala["navio"]["nome"]: escala for escala in resposta.json()["escalas"]}


def test_aparece_no_historico_com_a_hora_e_os_tempos(
    operador: TestClient, pronto: Database[Documento], bercos: list[str], pasta: Path
) -> None:
    assert importar(pronto, pasta) == (2, 0)

    escala = historico(operador, berco=bercos[0])["GOOD PROSPECT"]
    assert escala["do_historico"] is True
    assert escala["situacao"] == "CONCLUIDA"
    assert escala["chegou_em"] == "2026-01-10T11:00:00Z"  # 8 h em Brasília
    assert escala["carga"]["tipo"] == "CONTEINERES"
    assert escala["volume_estimado"] is False
    assert escala["tempos"]["espera_para_atracar_h"] == 12
    assert escala["tempos"]["operacao_h"] == 12


def test_o_que_a_fonte_nao_traz_fica_nulo(
    operador: TestClient, pronto: Database[Documento], pasta: Path
) -> None:
    importar(pronto, pasta)

    escala = historico(operador)["TENO"]
    assert (escala["carga"]["tipo"], escala["carga"]["volume"]) == (None, None)
    assert escala["atracacao"]["berco_identificador"] is None
    assert escala["atracacao"]["fim"] is None
    assert escala["navio"]["imo"] is None
    # A lista por situação também aceita quem não tem carga
    assert operador.get(f"{SANTOS}/escalas", params={"situacao": "CONCLUIDA"}).is_success


def test_chegada_igual_a_atracacao_nao_foi_informada(
    operador: TestClient, pronto: Database[Documento], pasta: Path
) -> None:
    direto = {**COMPLETA, "duvs": "302026", "imo": "", "navio": "DIRETO", "chegou_em": ""}
    # Como o banco guardava antes de o arquivo deixar a chegada vazia
    antigo = {**direto, "duvs": "402026", "navio": "ANTIGO", "chegou_em": direto["atracou_em"]}
    gravar(pasta, COMPLETA, direto, antigo)
    importar(pronto, pasta)

    periodo = {"de": "2026-01-10T03:00:00Z", "ate": "2026-01-11T03:00:00Z"}
    escalas = historico(operador, **periodo)
    assert set(escalas) == {"GOOD PROSPECT", "DIRETO", "ANTIGO"}
    for nome in ("DIRETO", "ANTIGO"):
        assert escalas[nome]["chegou_em"] is None
        assert escalas[nome]["tempos"]["espera_para_atracar_h"] is None
        assert escalas[nome]["tempos"]["estadia_h"] is None
        assert escalas[nome]["tempos"]["atracado_h"] == 14

    arquivo, _ = montar_planilha(
        "Porto de Santos",
        date(2026, 1, 1),
        date(2026, 1, 31),
        pronto["escalas"].find().sort("navio.nome"),
        datetime.now(UTC),
        Cobertura(historico_de=date(2026, 1, 1), historico_ate=date(2026, 6, 30)),
    )
    abas = load_workbook(BytesIO(arquivo))
    cabecalho, antiga, *_ = abas["Navios"].iter_rows(values_only=True)
    navio = dict(zip(cabecalho, antiga, strict=True))
    assert navio["Chegada"] == navio["Espera (h)"] == navio["Estadia (h)"] == "Não informado"
    resumo = [[v for v in linha if v is not None] for linha in abas["Resumo"].values]
    assert ["Espera para atracar", 12, 1, pytest.approx(1 / 3)] in resumo
    assert ["Tempo atracado", 14, 3, 1] in resumo
    assert any("fica fora das médias" in str(linha) for linha in resumo)
    assert dict(abas["Chegadas"].values)["10/01"] == 3


def test_nao_muda_o_que_esta_acontecendo_no_porto(
    operador: TestClient, pronto: Database[Documento], bercos: list[str], pasta: Path
) -> None:
    importar(pronto, pasta)

    painel = operador.get(f"{SANTOS}/painel").json()
    assert painel["fila"] == painel["esperadas"] == []
    assert [berco["escala"] for berco in painel["bercos"]] == [None, None]
    assert operador.get(f"{SANTOS}/alertas").json()["conflitos"] == []


def test_rodar_de_novo_atualiza_sem_duplicar(pronto: Database[Documento], pasta: Path) -> None:
    importar(pronto, pasta)
    gravar(pasta, COMPLETA, {**SEM_CARGA, "carga": "GRANEL_SOLIDO", "volume": "5000"})

    assert importar(pronto, pasta) == (2, 0)

    assert pronto["escalas"].count_documents({}) == 2
    teno = pronto["escalas"].find_one({"navio.nome": "TENO"})
    assert teno is not None
    assert teno["carga"]["volume"] == 5000


def test_junta_as_viagens_que_o_arquivo_novo_reconhece_como_uma_so(
    pronto: Database[Documento], pasta: Path
) -> None:
    gravar(pasta, {**SEM_CARGA, "duvs": "202026"}, {**SEM_CARGA, "duvs": "212026"})
    importar(pronto, pasta)
    gravar(pasta, SEM_CARGA)

    importar(pronto, pasta)

    [teno] = pronto["escalas"].find()
    assert teno["importacao"]["chaves"] == ["202026", "212026"]


def test_quem_o_sistema_acompanhou_fica_como_esta(
    operador: TestClient, pronto: Database[Documento], bercos: list[str], pasta: Path
) -> None:
    navio = {"nome": "Good", "comprimento_m": 200, "capacidade": 5000, "imo": "9321031"}
    incluir(operador, navio=navio, chegou_em="2026-01-10T12:00:00Z")

    assert importar(pronto, pasta) == (1, 1)

    assert set(historico(operador)) == {"Good", "TENO"}


def test_a_chave_da_viagem_tambem_evita_repetir(
    operador: TestClient, pronto: Database[Documento], pasta: Path
) -> None:
    incluir(operador, "Teno")
    pronto["escalas"].update_one(
        {}, {"$set": {"importacao": {"chaves": ["212026"], "recebido": {}}}}
    )

    assert importar(pronto, pasta) == (1, 1)


def test_remover_desfaz_so_a_importacao(
    operador: TestClient, pronto: Database[Documento], bercos: list[str], pasta: Path
) -> None:
    atual = incluir(operador, chegou_em=ha(5))
    assert atracar(operador, atual, bercos[0]) == 201
    importar(pronto, pasta)

    assert remover(pronto) == 2

    assert set(historico(operador)) == {"Aurora"}
    cobertura = operador.get(f"{SANTOS}/historico/opcoes").json()["cobertura"]
    assert cobertura["historico_de"] is None


def test_informa_os_dias_cobertos(
    operador: TestClient, pronto: Database[Documento], pasta: Path
) -> None:
    importar(pronto, pasta)

    assert operador.get(f"{SANTOS}/historico/opcoes").json()["cobertura"] == {
        "acompanhado_desde": None,
        "historico_de": "2026-01-01",
        "historico_ate": "2026-06-30",
    }


def test_so_o_historico_pode_ficar_sem_carga(
    operador: TestClient, pronto: Database[Documento]
) -> None:
    incluir(operador)
    with pytest.raises(WriteError):
        pronto["escalas"].update_one({}, {"$set": {"carga.tipo": None}})


def test_o_arquivo_do_repositorio_esta_inteiro(pronto: Database[Documento]) -> None:
    importadas, repetidas = importar(pronto)

    assert repetidas == 0
    assert importadas == pronto["escalas"].count_documents({})
    assert (
        pronto["escalas"].count_documents(
            {"chegou_em": {"$lt": datetime(2026, 1, 1, 3, tzinfo=UTC)}}
        )
        == 0
    )
    # A fonte não registra a chegada em Paranaguá, só a atracação
    assert not any(
        chegada_informada(escala) for escala in pronto["escalas"].find({"porto_id": "paranagua"})
    )
    # Nenhum evento antes do anterior
    fora_de_ordem = {
        "$expr": {
            "$or": [
                {"$lt": ["$atracacao.inicio", "$chegou_em"]},
                {
                    "$and": [
                        {"$ne": ["$atracacao.fim", None]},
                        {"$lt": ["$atracacao.fim", "$atracacao.inicio"]},
                    ]
                },
            ]
        }
    }
    assert pronto["escalas"].count_documents(fora_de_ordem) == 0


def test_a_planilha_diz_o_que_nao_foi_informado(
    operador: TestClient, pronto: Database[Documento], pasta: Path
) -> None:
    importar(pronto, pasta)

    arquivo, navios = montar_planilha(
        "Porto de Santos",
        date(2026, 1, 1),
        date(2026, 6, 30),
        pronto["escalas"].find().sort("chegou_em"),
        datetime.now(UTC),
        Cobertura(historico_de=date(2026, 1, 1), historico_ate=date(2026, 6, 30)),
    )

    assert navios == 2
    pasta_do_excel = load_workbook(BytesIO(arquivo))
    _, completa, sem_carga = pasta_do_excel["Navios"].iter_rows(values_only=True)
    assert completa[3:6] == ("Contêineres", 427, "unidades")
    assert sem_carga[3:6] == ("Não informado",) * 3
    resumo = [
        [valor for valor in linha if valor is not None]
        for linha in pasta_do_excel["Resumo"].iter_rows(values_only=True)
    ]
    assert ["Não informado", 1, 0.5, 0.5, "Não informado"] in resumo
    assert not any("Granel sólido" in linha for linha in resumo)
    assert not any("Dados incompletos" in linha for linha in resumo)
    assert any("Porto sem Papel" in str(linha) for linha in resumo)
