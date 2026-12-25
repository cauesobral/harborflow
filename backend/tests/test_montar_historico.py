import csv
from pathlib import Path

import pytest

from scripts.montar_historico import completar, gravar, ler_estadias, nome_do_berco

ESTADIA = {
    "DUV": "102026",
    "Porto - Bitrigrama": "BRSSZ",
    "Embarcacao - IMO": "9321031",
    "Embarcacao - Nome": "GOOD PROSPECT (REB)",
    "Estadia - Motivos Atracacao": "Carga e Descarga",
    "Estadia - Chegada no Porto": "2026-01-10 08:00:00.0000000",
    "Estadia - Atracacao": "2026-01-10 20:00:00.0000000",
    "Estadia - Desatracacao": "2026-01-13 10:00:00.0000000",
    "Porto Origem - Nome": "SINGAPURA",
    "Porto Destino - Nome": "NULL",
}
ATRACACAO = {
    "IDAtracacao": "1",
    "CDTUP": "BRSSZ",
    "Berço": "TECON 3",
    "Data Atracação": "10/01/2026 20:00:00",
    "Data Desatracação": "11/01/2026 10:00:00",
    "Data Início Operação": "10/01/2026 21:00:00",
    "Data Término Operação": "11/01/2026 09:00:00",
    "Nº do IMO": "9321031",
}
SEGUNDA = {
    **ATRACACAO,
    "IDAtracacao": "2",
    "Berço": "AL 01",
    "Data Atracação": "12/01/2026 08:00:00",
    "Data Desatracação": "13/01/2026 10:00:00",
    "Data Início Operação": "12/01/2026 07:00:00",  # antes de atracar: não serve
    "Data Término Operação": "13/01/2026 09:00:00",
}


def carga(atracacao: str, natureza: str, unidades: str, peso: str, conta: str = "1") -> dict:
    return {
        "IDAtracacao": atracacao,
        "Natureza da Carga": natureza,
        "FlagMCOperacaoCarga": conta,
        "QTCarga": unidades,
        "VLPesoCargaBruta": peso,
    }


CARGAS = (
    carga("1", "Carga Conteinerizada", "300", "5000,5"),
    carga("2", "Carga Conteinerizada", "100", "900"),
    carga("2", "Carga Conteinerizada", "50", "400", conta="0"),
    carga("1", "Granel Sólido", "0", "10,5"),
)


def escrever(arquivo: Path, linhas: tuple[dict, ...], separador: str, codificacao: str) -> None:
    with arquivo.open("w", encoding=codificacao, newline="") as texto:
        escritor = csv.DictWriter(texto, linhas[0], delimiter=separador)
        escritor.writeheader()
        escritor.writerows(linhas)


def montar(
    pasta: Path,
    *estadias: dict[str, str],
    atracacoes: tuple[dict, ...] = (ATRACACAO, SEGUNDA),
    separador: str = ",",
) -> list[dict[str, str]]:
    escrever(pasta / "estadias.csv", estadias, separador, "latin-1")
    escrever(pasta / "2026Atracacao.txt", atracacoes, ";", "utf-8-sig")
    escrever(pasta / "2026Carga.txt", CARGAS, ";", "utf-8-sig")
    gravar(completar(ler_estadias([pasta / "estadias.csv"], 2026), pasta, 2026), pasta / "2026.csv")
    with (pasta / "2026.csv").open(encoding="utf-8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def test_junta_o_navio_de_uma_fonte_com_os_bercos_e_a_carga_da_outra(tmp_path: Path) -> None:
    primeira, segunda = montar(tmp_path, ESTADIA)

    assert primeira["navio"] == "GOOD PROSPECT"
    assert (primeira["origem"], primeira["destino"]) == ("SINGAPURA", "")
    assert (primeira["carga"], primeira["volume"]) == ("CONTEINERES", "400")
    assert (primeira["berco"], segunda["berco"]) == ("Tecon 3", "Alamoa 1")
    assert primeira["operacao_inicio"] == "2026-01-10 21:00"
    assert segunda["operacao_inicio"] == segunda["operacao_fim"] == ""


def test_sem_todos_os_bercos_a_carga_fica_sem_informacao(tmp_path: Path) -> None:
    """A ANTAQ ainda não publicou a segunda atracação: o volume seria só uma parte."""
    [linha] = montar(tmp_path, ESTADIA, atracacoes=(ATRACACAO,))

    assert linha["carga"] == linha["volume"] == linha["berco"] == ""
    assert linha["saiu_em"] == "2026-01-13 10:00"


def test_le_o_outro_formato_e_junta_os_documentos_da_mesma_estadia(tmp_path: Path) -> None:
    embarque = {
        **ESTADIA,
        "DUV": "112026",
        "Estadia - Chegada no Porto": "11/01/2026 10:00",
        "Estadia - Atracacao": "12/01/2026 08:00",
        "Estadia - Desatracacao": "13/01/2026 10:00",
    }
    linhas = montar(tmp_path, ESTADIA, embarque, separador=";")

    assert {linha["duvs"] for linha in linhas} == {"102026 112026"}


@pytest.mark.parametrize(
    "mudanca",
    [
        {"Estadia - Motivos Atracacao": "Desembarque de Passageiros"},
        {"Estadia - Motivos Atracacao": "Abastecimento (Bunker),Carga,Off-shore"},
        {"Porto - Bitrigrama": "BRRIO"},
        {"Estadia - Chegada no Porto": "2025-12-31 23:00:00.0000000"},
        {"Estadia - Atracacao": "2026-01-09 20:00:00.0000000"},
    ],
)
def test_ignora_o_que_nao_e_escala_de_carga_do_ano(tmp_path: Path, mudanca: dict) -> None:
    assert montar(tmp_path, {**ESTADIA, **mudanca}) == []


@pytest.mark.parametrize(
    ("porto", "prefixo", "antaq", "nosso"),
    [
        ("santos", "", "CS.2", "Saboó 2"),
        ("santos", "", "CS 02 + CS 01", "Saboó 2 + Saboó 1"),
        ("santos", "", "ARM 35P1", "Armazém 35.1"),
        ("santos", "", "ARM FRIG/25", "Armazém 25"),
        ("santos", "", "ARMAZÉM 30", "Armazém 30"),
        ("santos", "", "IB BC", "Ilha Barnabé BC"),
        ("santos", "", "OUTEIRINHOS 1", "Outeirinhos 1"),
        ("santos", "DP World ", "Berço 1", "DP World 1"),
        ("paranagua", "", "Berço 201", "201"),
        ("paranagua", "Cattalini ", "Berço Externo 01", "Cattalini Externo 1"),
    ],
)
def test_escreve_o_berco_como_nas_listas_dos_portos(
    porto: str, prefixo: str, antaq: str, nosso: str
) -> None:
    assert nome_do_berco(porto, prefixo, antaq) == nosso


def test_chegada_repetida_da_atracacao_fica_vazia(tmp_path: Path) -> None:
    repetida = {**ESTADIA, "Estadia - Chegada no Porto": ESTADIA["Estadia - Atracacao"]}

    linhas = montar(tmp_path, repetida)

    assert {linha["chegou_em"] for linha in linhas} == {""}
    assert linhas[0]["atracou_em"] == "2026-01-10 20:00"
