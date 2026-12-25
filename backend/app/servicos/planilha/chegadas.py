"""Aba com as chegadas por dia, mês ou ano, e o gráfico delas, que vai para o resumo."""

from collections.abc import Mapping
from datetime import date, timedelta

from xlsxwriter import Workbook
from xlsxwriter.chart import Chart
from xlsxwriter.worksheet import Worksheet

from app.dominio.relatorio import Cobertura
from app.servicos.planilha.estilo import SEM_REGISTRO, Cor, Estilo
from app.servicos.planilha.resumo import Periodo

MESES = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
DIAS_MAX = 31
MESES_MAX = 36
# Com mais colunas que isto, os números em cima delas se atropelam
ROTULOS_MAX = 16


def escrever_chegadas(
    pasta: Workbook,
    aba: Worksheet,
    estilo: Estilo,
    chegadas: Mapping[date, int],
    periodo: Periodo,
    cobertura: Cobertura,
) -> Chart | None:
    """Devolve o gráfico, ou None se houver uma coluna só, que não compara nada."""
    unidade, intervalos = _intervalos(chegadas, periodo)
    aba.hide_gridlines(2)
    aba.freeze_panes(1, 0)
    aba.set_column(0, 1, 18)
    aba.set_row(0, 24)
    aba.write(0, 0, unidade, estilo.cabecalho)
    aba.write(0, 1, "Navios que chegaram", estilo.cabecalho_numerico)
    for i, (nome, inicio, fim) in enumerate(intervalos, start=1):
        total = sum(navios for dia, navios in chegadas.items() if inicio <= dia <= fim)
        aba.write(i, 0, nome, estilo.texto)
        if total or not cobertura.falta_em(inicio, fim):
            aba.write(i, 1, total, estilo.inteiro)
        else:  # zero diria que nenhum navio chegou
            aba.write(i, 1, SEM_REGISTRO, estilo.ausente_numerico)
    return _grafico(pasta, len(intervalos)) if len(intervalos) > 1 else None


def _intervalos(
    chegadas: Mapping[date, int], periodo: Periodo
) -> tuple[str, list[tuple[str, date, date]]]:
    """Nome, primeiro e último dia de cada intervalo, só até a última data que pode ter navio."""
    inicio, fim = periodo.de, max(periodo.ate_hoje, *chegadas)
    if (fim - inicio).days < DIAS_MAX:
        dias = [inicio + timedelta(days=i) for i in range((fim - inicio).days + 1)]
        return "Dia", [(f"{dia:%d/%m}", dia, dia) for dia in dias]
    meses = range(inicio.year * 12 + inicio.month - 1, fim.year * 12 + fim.month)
    if len(meses) <= MESES_MAX:
        primeiros = [date(mes // 12, mes % 12 + 1, 1) for mes in meses]
        return "Mês", [
            (
                f"{MESES[dia.month - 1]}/{dia.year}",
                max(dia, inicio),
                min((dia + timedelta(days=31)).replace(day=1) - timedelta(days=1), fim),
            )
            for dia in primeiros
        ]
    anos = range(min(chegadas).year, fim.year + 1)
    return "Ano", [
        (str(ano), max(date(ano, 1, 1), inicio), min(date(ano, 12, 31), fim)) for ano in anos
    ]


def _grafico(pasta: Workbook, linhas: int) -> Chart:
    grafico = pasta.add_chart({"type": "column"})
    letra = {"color": Cor.SUAVE, "size": 9}
    grafico.add_series(
        {
            "name": ["Chegadas", 0, 1],
            "categories": ["Chegadas", 1, 0, linhas, 0],
            "values": ["Chegadas", 1, 1, linhas, 1],
            "fill": {"color": Cor.LARANJA},
            "border": {"none": True},
            "gap": 45,
            "data_labels": {
                "value": linhas <= ROTULOS_MAX,
                "font": {"color": Cor.TINTA, "size": 9},
                # Sem número em cima dos dias sem navio
                "num_format": "#,##0;;",
            },
        }
    )
    grafico.set_legend({"none": True})
    grafico.set_title({"none": True})
    grafico.set_x_axis({"num_font": letra, "line": {"color": Cor.LINHA}, "major_tick_mark": "none"})
    grafico.set_y_axis(
        {
            "num_font": letra,
            "num_format": "#,##0",
            "min": 0,
            "line": {"none": True},
            "major_gridlines": {"visible": True, "line": {"color": Cor.LINHA, "width": 0.75}},
            "major_tick_mark": "none",
        }
    )
    grafico.set_chartarea({"border": {"none": True}, "fill": {"color": Cor.BRANCO}})
    return grafico
