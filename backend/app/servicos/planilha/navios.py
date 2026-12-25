"""Aba com uma linha por navio, para filtrar e ordenar."""

from collections.abc import Iterable
from datetime import datetime
from typing import Any

from xlsxwriter.worksheet import Worksheet

from app.banco import Documento
from app.dominio.escala import Carga, SituacaoDaEscala, TipoDeAtracacao
from app.dominio.politicas import NomeDaPolitica
from app.dominio.relatorio import Resumo
from app.servicos.conversao import para_escala, para_linha_do_tempo, volume_estimado
from app.servicos.planilha.estilo import (
    CARGAS,
    FUSO,
    NAO_INFORMADO,
    SITUACOES,
    UNIDADES,
    Estilo,
)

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

# Nome, largura e formato de cada coluna
COLUNAS = (
    ("Navio", 28, "destaque"),
    ("IMO", 15, "texto"),
    ("Status", 13, "texto"),
    ("Carga", 16, "texto"),
    ("Volume", 12, "inteiro"),
    ("Unidade", 21, "texto"),
    ("Origem", 20, "texto"),
    ("Destino", 20, "texto"),
    ("Comprimento (m)", 20, "decimal"),
    ("Calado (m)", 16, "decimal"),
    ("Tipo de atracação", 21, "texto"),
    ("Berços", 20, "texto"),
    ("Chegada", 18, "data"),
    ("Atracação", 18, "data"),
    ("Início da operação", 22, "data"),
    ("Fim da operação", 20, "data"),
    ("Saída", 18, "data"),
    ("Espera (h)", 16, "decimal"),
    ("Operação (h)", 18, "decimal"),
    ("Atracado (h)", 18, "decimal"),
    ("Estadia (h)", 17, "decimal"),
    ("Política", 21, "texto"),
)
NUMERICAS = ("inteiro", "decimal")


def escrever_navios(aba: Worksheet, estilo: Estilo, escalas: Iterable[Documento]) -> Resumo:
    aba.hide_gridlines(2)
    aba.freeze_panes(1, 1)
    aba.set_landscape()
    aba.set_paper(9)
    aba.fit_to_pages(1, 0)
    aba.repeat_rows(0)
    aba.set_footer("&L&A&RPágina &P de &N")
    aba.set_row(0, 32)
    formatos = [getattr(estilo, formato) for _, _, formato in COLUNAS]
    ausentes = [
        estilo.ausente_numerico if formato in NUMERICAS else estilo.ausente
        for _, _, formato in COLUNAS
    ]
    for i, (nome, largura, formato) in enumerate(COLUNAS):
        aba.set_column(i, i, largura)
        aba.write(
            0, i, nome, estilo.cabecalho_com_filtro if formato in NUMERICAS else estilo.cabecalho
        )
    resumo = Resumo()
    for documento in escalas:
        valores = _linha(documento, resumo)
        for coluna, valor in enumerate(valores):
            formato = formatos[coluna]
            if valor == NAO_INFORMADO:
                formato = ausentes[coluna]
            elif coluna == 2:
                formato = estilo.situacoes[valor]
            aba.write(resumo.navios, coluna, valor, formato)
    if resumo.navios:
        aba.autofilter(0, 0, resumo.navios, len(COLUNAS) - 1)
    else:
        aba.write(1, 0, "Nenhum navio registrado no período. Veja o aviso na aba Resumo.")
    return resumo


def _linha(documento: Documento, resumo: Resumo) -> tuple[Any, ...]:
    """Vazio é a etapa que ainda não aconteceu; o que o porto não publicou vem escrito."""
    escala = para_escala(documento)
    situacao = SituacaoDaEscala(documento["situacao"])
    tempos = para_linha_do_tempo(documento).tempos()
    estimado = volume_estimado(documento)
    chegada = _local(documento.get("chegou_em"))
    resumo.incluir(situacao, escala.carga, tempos, estimado, chegada and chegada.date())
    do_historico = documento.get("importacao", {}).get("historico", False)
    resumo.tem_historico |= do_historico
    atual = documento.get("atracacao")
    atracacoes = [*documento.get("atracacoes_anteriores", []), *([atual] if atual else [])]
    inicios = [a["operacao_inicio"] for a in atracacoes if a.get("operacao_inicio")]
    saiu = situacao == SituacaoDaEscala.CONCLUIDA
    operou = bool(atual and atual.get("operacao_fim"))
    # De quem já saiu não falta acontecer nada: o que está vazio não foi informado
    pendente = NAO_INFORMADO if saiu else None
    return (
        escala.navio.nome,
        escala.navio.imo or NAO_INFORMADO,
        SITUACOES[situacao],
        *_carga(escala.carga, estimado),
        escala.carga.origem or NAO_INFORMADO,
        escala.carga.destino or NAO_INFORMADO,
        _ou(escala.navio.comprimento_m, NAO_INFORMADO),
        _ou(escala.calado_m, NAO_INFORMADO),
        NAO_INFORMADO if do_historico else TIPOS_DE_ATRACACAO[escala.tipo_de_atracacao],
        ", ".join(a["berco_identificador"] for a in atracacoes if a["berco_identificador"])
        or pendente,
        _ou(chegada, NAO_INFORMADO),
        _ou(_local(atracacoes[0]["inicio"]), NAO_INFORMADO) if atracacoes else pendente,
        _ou(_local(inicios[0] if inicios else None), pendente),
        _ou(_local(atual.get("operacao_fim") if atual else None), pendente),
        _ou(_local(atual["fim"] if atual else None), pendente),
        _ou(tempos.espera_para_atracar_h, pendente),
        # Antes do fim, seriam só uma parte do tempo
        _ou(tempos.operacao_h, pendente) if saiu or operou else None,
        _ou(tempos.atracado_h, pendente) if saiu else None,
        _ou(tempos.estadia_h, pendente) if saiu else None,
        NAO_INFORMADO if do_historico else _criterio(atracacoes[0]) if atracacoes else None,
    )


def _carga(carga: Carga, estimado: bool) -> tuple[str, float | str, str]:
    """Tipo, volume e unidade."""
    if carga.tipo is None or carga.volume is None:
        return NAO_INFORMADO, NAO_INFORMADO, NAO_INFORMADO
    unidade = UNIDADES[carga.tipo]
    return CARGAS[carga.tipo], float(carga.volume), f"{unidade} (estimado)" if estimado else unidade


def _criterio(atracacao: Documento) -> str:
    if politica := atracacao["politica"]:
        return POLITICAS[NomeDaPolitica(politica)]
    return "Escolha manual" if atracacao.get("operador_id") else "Informado pelo porto"


def _ou(valor: Any, ausente: str | None) -> Any:
    """Não usa `or`, porque zero é um valor."""
    return ausente if valor is None else valor


def _local(em: datetime | None) -> datetime | None:
    """O Excel não guarda fuso: vale a hora de Brasília, a dos portos atendidos."""
    return em and em.astimezone(FUSO).replace(tzinfo=None)
