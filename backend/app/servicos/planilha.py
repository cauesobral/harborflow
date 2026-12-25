"""Planilha do relatório: uma aba com o resumo do período e outra com os navios."""

from collections.abc import Iterable
from datetime import date, datetime
from io import BytesIO
from typing import Any
from zoneinfo import ZoneInfo

from xlsxwriter import Workbook
from xlsxwriter.format import Format
from xlsxwriter.worksheet import Worksheet

from app.banco import Documento
from app.dominio.escala import SituacaoDaEscala, TipoCarga, TipoDeAtracacao
from app.dominio.politicas import NomeDaPolitica
from app.dominio.relatorio import Media, Resumo
from app.servicos.conversao import para_escala, para_linha_do_tempo, volume_estimado

FUSO = ZoneInfo("America/Sao_Paulo")

SITUACOES = {
    SituacaoDaEscala.NA_FILA: "Na fila",
    SituacaoDaEscala.ATRACADA: "Atracado",
    SituacaoDaEscala.CONCLUIDA: "Saiu",
    SituacaoDaEscala.CANCELADA: "Cancelado",
}
CARGAS = {
    TipoCarga.CONTEINERES: "Contêineres",
    TipoCarga.GRANEL_SOLIDO: "Granel sólido",
    TipoCarga.GRANEL_LIQUIDO: "Granel líquido",
    TipoCarga.CARGA_GERAL: "Carga geral",
}
TIPOS_DE_ATRACACAO = {
    TipoDeAtracacao.IMEDIATA: "Imediata",
    TipoDeAtracacao.PREFERENCIAL: "Preferencial",
    TipoDeAtracacao.PRIORITARIA: "Prioritária",
    TipoDeAtracacao.SEQUENCIAL: "Sequencial",
}
POLITICAS = {
    NomeDaPolitica.TIPO_DE_ATRACACAO: "Tipo de atracação",
    NomeDaPolitica.ORDEM_DE_CHEGADA: "Ordem de chegada",
}

# Nome e largura de cada coluna da aba de navios
COLUNAS = (
    ("Navio", 26),
    ("IMO", 10),
    ("Status", 11),
    ("Carga", 15),
    ("Volume", 11),
    ("Unidade", 20),
    ("Origem", 18),
    ("Destino", 18),
    ("Comprimento (m)", 16),
    ("Calado (m)", 11),
    ("Tipo de atracação", 18),
    ("Berços", 14),
    ("Chegada", 17),
    ("Atracação", 17),
    ("Início da operação", 18),
    ("Fim da operação", 17),
    ("Saída", 17),
    ("Espera (h)", 11),
    ("Operação (h)", 13),
    ("Atracado (h)", 13),
    ("Estadia (h)", 12),
    ("Política", 18),
)


def montar_planilha(
    porto: str, de: date, ate: date, escalas: Iterable[Documento], agora: datetime
) -> tuple[bytes, int]:
    """Devolve o arquivo .xlsx e o total de navios. Lê uma escala por vez, sem juntar todas."""
    arquivo = BytesIO()
    opcoes = {
        "constant_memory": True,
        # O nome de um navio nunca é uma fórmula nem um link
        "strings_to_formulas": False,
        "strings_to_urls": False,
        "default_date_format": "dd/mm/yyyy hh:mm",
    }
    with Workbook(arquivo, opcoes) as pasta:
        negrito = pasta.add_format({"bold": True})
        aba_do_resumo = pasta.add_worksheet("Resumo")
        resumo = _escrever_navios(pasta, negrito, escalas)
        _escrever_resumo(aba_do_resumo, negrito, _cabecalho(porto, de, ate, agora), resumo)
    return arquivo.getvalue(), resumo.navios


def _escrever_navios(pasta: Workbook, negrito: Format, escalas: Iterable[Documento]) -> Resumo:
    aba = pasta.add_worksheet("Navios")
    decimal = pasta.add_format({"num_format": "#,##0.0"})
    for i, (_, largura) in enumerate(COLUNAS):
        aba.set_column(i, i, largura)
    aba.freeze_panes(1, 1)
    aba.write_row(0, 0, [nome for nome, _ in COLUNAS], negrito)
    resumo = Resumo()
    for documento in escalas:
        valores = _linha(documento, resumo)
        for coluna, valor in enumerate(valores):
            if valor is not None:
                formato = decimal if isinstance(valor, float) else None
                aba.write(resumo.navios, coluna, valor, formato)
    aba.autofilter(0, 0, resumo.navios, len(COLUNAS) - 1)
    return resumo


def _linha(documento: Documento, resumo: Resumo) -> tuple[Any, ...]:
    escala = para_escala(documento)
    situacao = SituacaoDaEscala(documento["situacao"])
    tempos = para_linha_do_tempo(documento).tempos()
    estimado = volume_estimado(documento)
    resumo.incluir(situacao, escala.carga, tempos, estimado)
    unidade = "unidades" if escala.carga.tipo == TipoCarga.CONTEINERES else "t"
    atual = documento.get("atracacao")
    atracacoes = [*documento.get("atracacoes_anteriores", []), *([atual] if atual else [])]
    inicios = [a["operacao_inicio"] for a in atracacoes if a.get("operacao_inicio")]
    politica = atracacoes[0]["politica"] if atracacoes else None
    return (
        escala.navio.nome,
        escala.navio.imo,
        SITUACOES[situacao],
        CARGAS[escala.carga.tipo],
        float(escala.carga.volume),
        f"{unidade} (estimado)" if estimado else unidade,
        escala.carga.origem,
        escala.carga.destino,
        _numero(escala.navio.comprimento_m),
        _numero(escala.calado_m),
        TIPOS_DE_ATRACACAO[escala.tipo_de_atracacao],
        ", ".join(a["berco_identificador"] for a in atracacoes),
        _local(documento.get("chegou_em")),
        _local(atracacoes[0]["inicio"] if atracacoes else None),
        _local(inicios[0] if inicios else None),
        _local(atual.get("operacao_fim") if atual else None),
        _local(atual["fim"] if atual else None),
        tempos.espera_para_atracar_h,
        tempos.operacao_h,
        tempos.atracado_h,
        tempos.estadia_h,
        (POLITICAS[NomeDaPolitica(politica)] if politica else "Escolha manual")
        if atracacoes
        else None,
    )


def _numero(valor: float | None) -> float | None:
    return None if valor is None else float(valor)


def _local(em: datetime | None) -> datetime | None:
    """O Excel não guarda fuso: vale a hora de Brasília, a dos portos atendidos."""
    return em and em.astimezone(FUSO).replace(tzinfo=None)


def _cabecalho(porto: str, de: date, ate: date, agora: datetime) -> list[tuple[str, str]]:
    return [
        ("Porto", porto),
        ("Chegadas", f"{de:%d/%m/%Y} a {ate:%d/%m/%Y}"),
        ("Gerado em", f"{agora.astimezone(FUSO):%d/%m/%Y %H:%M}, horário de Brasília"),
    ]


def _escrever_resumo(
    aba: Worksheet, negrito: Format, cabecalho: list[tuple[str, str]], resumo: Resumo
) -> None:
    linhas: list[tuple[Any, ...]] = [
        *cabecalho,
        (),
        ("Navios", resumo.navios),
        *((nome, resumo.por_situacao[situacao]) for situacao, nome in SITUACOES.items()),
        (),
        ("Tempo médio de espera (h)", _media(resumo.espera_para_atracar_h)),
        ("Tempo médio atracado (h)", _media(resumo.atracado_h)),
        ("Estadia média (h)", _media(resumo.estadia_h)),
        (),
        ("Carga", "Navios", "Volume dos que já saíram"),
        *(
            (
                f"{nome} (volume estimado)" if tipo in resumo.com_estimativa else nome,
                resumo.navios_por_carga[tipo],
                resumo.volume_por_carga[tipo],
            )
            for tipo, nome in CARGAS.items()
        ),
    ]
    aba.set_column(0, 0, 28)
    aba.set_column(1, 1, 38)
    aba.set_column(2, 2, 26)
    for i, (rotulo, *valores) in enumerate(linha or ("",) for linha in linhas):
        aba.write(i, 0, rotulo, negrito)
        aba.write_row(i, 1, valores)


def _media(media: Media) -> float | str:
    return "Sem registro" if media.valor is None else round(media.valor, 1)
