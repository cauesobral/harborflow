"""Aba com uma linha por navio, para filtrar e ordenar."""

from collections.abc import Iterable
from datetime import datetime
from typing import Any

from xlsxwriter.worksheet import Worksheet

from app.banco import Documento
from app.dominio.escala import Carga, SituacaoDaEscala, TipoDeAtracacao
from app.dominio.politicas import NomeDaPolitica
from app.dominio.relatorio import Resumo
from app.mensagens import Tradutor
from app.servicos.conversao import (
    chegada_informada,
    para_escala,
    para_linha_do_tempo,
    volume_estimado,
)
from app.servicos.planilha.estilo import (
    CARGAS,
    FUSO,
    NAO_INFORMADO,
    SITUACOES,
    UNIDADES,
    Estilo,
    largura,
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
ESTIMADO = "{unidade} (estimado)"
ESCOLHA_MANUAL = "Escolha manual"
INFORMADO_PELO_PORTO = "Informado pelo porto"


def escrever_navios(aba: Worksheet, estilo: Estilo, escalas: Iterable[Documento]) -> Resumo:
    t = estilo.t
    aba.hide_gridlines(2)
    aba.freeze_panes(1, 1)
    aba.set_landscape()
    aba.set_paper(9)
    aba.fit_to_pages(1, 0)
    aba.repeat_rows(0)
    aba.set_footer(f"&L&A&R{t('Página {pagina} de {paginas}', pagina='&P', paginas='&N')}")
    aba.set_row(0, 32)
    formatos = [getattr(estilo, formato) for _, _, formato in COLUNAS]
    ausentes = [
        estilo.ausente_numerico if formato in NUMERICAS else estilo.ausente
        for _, _, formato in COLUNAS
    ]
    conteudos = _conteudos(t)
    for i, (original, minima, formato) in enumerate(COLUNAS):
        nome = t(original)
        # Depois do título fica a seta do filtro
        folga = largura(nome) + (5 if formato in NUMERICAS else 4)
        textos = conteudos.get(original, [])
        aba.set_column(i, i, max(minima, folga, *(largura(texto) + 2 for texto in textos)))
        aba.write(
            0, i, nome, estilo.cabecalho_com_filtro if formato in NUMERICAS else estilo.cabecalho
        )
    resumo = Resumo()
    for documento in escalas:
        valores = _linha(documento, resumo, t)
        for coluna, valor in enumerate(valores):
            formato = formatos[coluna]
            if valor == estilo.nao_informado:
                formato = ausentes[coluna]
            elif coluna == 2:
                formato = estilo.situacoes[valor]
            aba.write(resumo.navios, coluna, valor, formato)
    if resumo.navios:
        aba.autofilter(0, 0, resumo.navios, len(COLUNAS) - 1)
    else:
        aba.write(1, 0, t("Nenhum navio registrado no período. Veja o aviso na aba Resumo."))
    return resumo


def _conteudos(t: Tradutor) -> dict[str, list[str]]:
    """Os textos que cada coluna pode ter, para que caibam nela em qualquer idioma."""
    unidades = [t(unidade) for unidade in UNIDADES.values()]
    return {
        "Status": [t(nome) for nome in SITUACOES.values()],
        "Carga": [t(nome) for nome in CARGAS.values()],
        "Unidade": [t(ESTIMADO, unidade=unidade) for unidade in unidades],
        "Tipo de atracação": [t(nome) for nome in TIPOS_DE_ATRACACAO.values()],
        "Política": [
            t(nome) for nome in (*POLITICAS.values(), ESCOLHA_MANUAL, INFORMADO_PELO_PORTO)
        ],
    }


def _linha(documento: Documento, resumo: Resumo, t: Tradutor) -> tuple[Any, ...]:
    """Vazio é a etapa que ainda não aconteceu; o que o porto não publicou vem escrito."""
    nao_informado = t(NAO_INFORMADO)
    escala = para_escala(documento)
    situacao = SituacaoDaEscala(documento["situacao"])
    tempos = para_linha_do_tempo(documento).tempos()
    estimado = volume_estimado(documento)
    chegada = _local(chegada_informada(documento))
    # Sem a chegada, o navio conta no dia em que atracou
    dia = chegada or _local(documento.get("chegou_em"))
    resumo.incluir(situacao, escala.carga, tempos, estimado, dia and dia.date())
    resumo.sem_chegada += chegada is None
    do_historico = documento.get("importacao", {}).get("historico", False)
    resumo.tem_historico |= do_historico
    atual = documento.get("atracacao")
    atracacoes = [*documento.get("atracacoes_anteriores", []), *([atual] if atual else [])]
    inicios = [a["operacao_inicio"] for a in atracacoes if a.get("operacao_inicio")]
    saiu = situacao == SituacaoDaEscala.CONCLUIDA
    operou = bool(atual and atual.get("operacao_fim"))
    # De quem já saiu não falta acontecer nada: o que está vazio não foi informado
    pendente = nao_informado if saiu else None
    return (
        escala.navio.nome,
        escala.navio.imo or nao_informado,
        t(SITUACOES[situacao]),
        *_carga(escala.carga, estimado, t),
        escala.carga.origem or nao_informado,
        escala.carga.destino or nao_informado,
        _ou(escala.navio.comprimento_m, nao_informado),
        _ou(escala.calado_m, nao_informado),
        nao_informado if do_historico else t(TIPOS_DE_ATRACACAO[escala.tipo_de_atracacao]),
        ", ".join(a["berco_identificador"] for a in atracacoes if a["berco_identificador"])
        or pendente,
        _ou(chegada, nao_informado),
        _ou(_local(atracacoes[0]["inicio"]), nao_informado) if atracacoes else pendente,
        _ou(_local(inicios[0] if inicios else None), pendente),
        _ou(_local(atual.get("operacao_fim") if atual else None), pendente),
        _ou(_local(atual["fim"] if atual else None), pendente),
        # Quem já atracou terminou de esperar
        _ou(tempos.espera_para_atracar_h, nao_informado if atual else pendente),
        # Antes do fim, seriam só uma parte do tempo
        _ou(tempos.operacao_h, pendente) if saiu or operou else None,
        _ou(tempos.atracado_h, pendente) if saiu else None,
        _ou(tempos.estadia_h, pendente) if saiu else None,
        nao_informado if do_historico else _criterio(atracacoes[0], t) if atracacoes else None,
    )


def _carga(carga: Carga, estimado: bool, t: Tradutor) -> tuple[str, float | str, str]:
    """Tipo, volume e unidade."""
    if carga.tipo is None or carga.volume is None:
        nao_informado = t(NAO_INFORMADO)
        return nao_informado, nao_informado, nao_informado
    unidade = t(UNIDADES[carga.tipo])
    if estimado:
        unidade = t(ESTIMADO, unidade=unidade)
    return t(CARGAS[carga.tipo]), float(carga.volume), unidade


def _criterio(atracacao: Documento, t: Tradutor) -> str:
    if politica := atracacao["politica"]:
        return t(POLITICAS[NomeDaPolitica(politica)])
    return t(ESCOLHA_MANUAL if atracacao.get("operador_id") else INFORMADO_PELO_PORTO)


def _ou(valor: Any, ausente: str | None) -> Any:
    """Não usa `or`, porque zero é um valor."""
    return ausente if valor is None else valor


def _local(em: datetime | None) -> datetime | None:
    """O Excel não guarda fuso: vale a hora de Brasília, a dos portos atendidos."""
    return em and em.astimezone(FUSO).replace(tzinfo=None)
