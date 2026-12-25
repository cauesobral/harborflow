"""Planilha do relatório: o resumo do período, os navios e as chegadas ao longo do tempo."""

from collections.abc import Iterable
from datetime import date, datetime
from io import BytesIO

from xlsxwriter import Workbook

from app.banco import Documento
from app.dominio.relatorio import Cobertura
from app.servicos.planilha.chegadas import escrever_chegadas
from app.servicos.planilha.estilo import FUSO, Cor, Estilo
from app.servicos.planilha.navios import escrever_navios
from app.servicos.planilha.resumo import Periodo, escrever_resumo

__all__ = ["FUSO", "montar_planilha"]


def montar_planilha(
    porto: str,
    de: date,
    ate: date,
    escalas: Iterable[Documento],
    agora: datetime,
    cobertura: Cobertura,
) -> tuple[bytes, int]:
    """Devolve o arquivo .xlsx e o total de navios. Lê uma escala por vez, sem juntar todas."""
    arquivo = BytesIO()
    opcoes = {
        "constant_memory": True,
        # O nome de um navio nunca é uma fórmula nem um link
        "strings_to_formulas": False,
        "strings_to_urls": False,
    }
    periodo = Periodo(porto, de, ate, agora.astimezone(FUSO))
    with Workbook(arquivo, opcoes) as pasta:
        pasta.set_properties({"title": f"Relatório de navios, {porto}", "author": "HarborFlow"})
        estilo = Estilo(pasta)
        aba_do_resumo, aba_dos_navios = (pasta.add_worksheet(n) for n in ("Resumo", "Navios"))
        aba_do_resumo.set_tab_color(Cor.LARANJA)
        aba_dos_navios.set_tab_color(Cor.MARROM)
        resumo = escrever_navios(aba_dos_navios, estilo, escalas)
        grafico = None
        if resumo.navios:
            aba_das_chegadas = pasta.add_worksheet("Chegadas")
            aba_das_chegadas.set_tab_color(Cor.MARROM)
            grafico = escrever_chegadas(
                pasta, aba_das_chegadas, estilo, resumo.chegadas, periodo, cobertura
            )
        escrever_resumo(aba_do_resumo, estilo, periodo, resumo, cobertura, grafico)
    return arquivo.getvalue(), resumo.navios
