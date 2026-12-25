"""Primeira aba: a marca, os avisos sobre os dados e os números do período."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime
from math import ceil
from pathlib import Path
from typing import Any

from xlsxwriter.chart import Chart
from xlsxwriter.format import Format
from xlsxwriter.worksheet import Worksheet

from app.dominio.escala import SituacaoDaEscala
from app.dominio.relatorio import Cobertura, Media, Resumo
from app.mensagens import Tradutor
from app.servicos.planilha.estilo import (
    CARGAS,
    SEM_REGISTRO,
    Cor,
    Estilo,
    dia_por_extenso,
    largura,
)

# Desenhada com o triplo do tamanho, para não borrar na impressão nem em telas de alta resolução
LOGO = Path(__file__).with_name("logo.png")
ESCALA_DA_LOGO = 1 / 3

# Uma margem de cada lado e dez colunas iguais, da B à K
MARGEM, PRIMEIRA, ULTIMA, FIM = 0, 1, 10, 11
LARGURA = 12
LARGURA_DO_GRAFICO = 890
LINHAS_DO_GRAFICO = 13
LETRAS_POR_LINHA = 120

INDICADORES = {
    SituacaoDaEscala.NA_FILA: "Na fila",
    SituacaoDaEscala.ATRACADA: "Atracados",
    SituacaoDaEscala.CONCLUIDA: "Já saíram",
    SituacaoDaEscala.CANCELADA: "Cancelados",
}


@dataclass(frozen=True, slots=True)
class Periodo:
    porto: str
    de: date
    ate: date
    gerado_em: datetime  # no horário de Brasília

    @property
    def ate_hoje(self) -> date:
        """O último dia que já pode ter chegadas."""
        return max(self.de, min(self.ate, self.gerado_em.date()))


def avisos(
    periodo: Periodo, resumo: Resumo, cobertura: Cobertura, t: Tradutor
) -> Iterator[tuple[str, str]]:
    """O que falta nos dados, para que a falta não pareça um porto parado."""
    if periodo.de > periodo.gerado_em.date():
        yield (
            t("Período no futuro"),
            t("As datas pedidas ainda não chegaram, e por isso não há navios."),
        )
        return
    if not resumo.navios:
        falta = t(
            "O HarborFlow não tem nenhuma chegada registrada no {porto} nestas datas. "
            "Isso quer dizer que faltam dados, e não que o porto ficou parado.",
            porto=periodo.porto,
        )
        yield t("Sem dados deste período"), " ".join([falta, *_desde(cobertura, t)])
    elif cobertura.falta_em(periodo.de, periodo.ate_hoje):
        falta = t(
            "Parte deste período não foi acompanhada, e o porto recebeu mais navios do que os "
            "listados aqui."
        )
        yield t("Dados incompletos"), " ".join([falta, *_desde(cobertura, t)])
    if n := cobertura.sem_chegada:
        yield (
            t("Navios sem data de chegada"),
            t(
                "1 navio esteve no porto neste período, mas ficou fora do relatório porque o porto "
                "não publicou a data de chegada."
            )
            if n == 1
            else t(
                "{total} navios estiveram no porto neste período, mas ficaram fora do relatório "
                "porque o porto não publicou a data de chegada.",
                total=n,
            ),
        )


def _desde(cobertura: Cobertura, t: Tradutor) -> Iterator[str]:
    if cobertura.historico_de and cobertura.historico_ate:
        yield t(
            "Há dados históricos de {de} a {ate}.",
            de=dia_por_extenso(cobertura.historico_de, t),
            ate=dia_por_extenso(cobertura.historico_ate, t),
        )
    if cobertura.acompanhado_desde:
        dia = dia_por_extenso(cobertura.acompanhado_desde, t)
        yield (
            t(
                "O acompanhamento diário começou em {dia}; de antes disso, fora dos dados "
                "históricos, faltam navios.",
                dia=dia,
            )
            if cobertura.historico_ate
            else t(
                "O acompanhamento diário começou em {dia}; de antes disso, só constam os navios "
                "que ainda estavam no porto.",
                dia=dia,
            )
        )


def escrever_resumo(
    aba: Worksheet,
    estilo: Estilo,
    periodo: Periodo,
    resumo: Resumo,
    cobertura: Cobertura,
    grafico: Chart | None,
) -> None:
    aba.hide_gridlines(2)
    aba.set_paper(9)
    aba.fit_to_pages(1, 1)
    aba.center_horizontally()
    aba.set_column(MARGEM, MARGEM, 2)
    aba.set_column(PRIMEIRA, ULTIMA, LARGURA)
    aba.set_column(FIM, FIM, 2)
    escritor = _Escritor(aba, estilo)
    escritor.cabecalho(periodo)
    for titulo, texto in avisos(periodo, resumo, cobertura, estilo.t):
        escritor.aviso(titulo, texto)
    # Sem navios, uma lista de zeros pareceria um porto parado
    if not resumo.navios:
        return
    escritor.indicadores(resumo)
    if grafico:
        escritor.grafico(grafico)
    escritor.cargas(resumo)
    escritor.tempos(resumo)
    escritor.como_ler(
        estimou=resumo.tem_estimativa,
        tem_historico=resumo.tem_historico,
        sem_chegada=resumo.sem_chegada > 0,
    )


class _Escritor:
    """Escreve de cima para baixo: no modo de pouca memória, não dá para voltar a uma linha."""

    def __init__(self, aba: Worksheet, estilo: Estilo) -> None:
        self._aba = aba
        self._estilo = estilo
        self._t = estilo.t
        self._caixa = {
            "left": 5,
            "bg_color": Cor.CREME,
            "align": estilo.inicio,
            "indent": 1,
        }
        self._linha = 0

    def _faixa(self, texto: object, formato: Format, de: int = PRIMEIRA, ate: int = ULTIMA) -> None:
        self._aba.merge_range(self._linha, de, self._linha, ate, texto, formato)

    def _avancar(self, altura: float | None = None) -> None:
        if altura:
            self._aba.set_row(self._linha, altura)
        self._linha += 1

    def cabecalho(self, periodo: Periodo) -> None:
        t = self._t
        novo = self._estilo.novo
        de, ate, dia = (dia_por_extenso(d, t) for d in (periodo.de, periodo.ate, periodo.gerado_em))
        fundo = {"bg_color": Cor.CREME}
        linhas: tuple[tuple[str, dict[str, Any], int], ...] = (
            ("", {}, 12),
            (
                t("Relatório de navios"),
                {"font_size": 22, "bold": True, "font_color": Cor.MARROM},
                32,
            ),
            (periodo.porto, {"font_size": 14, "bold": True}, 22),
            (t("Chegadas de {de} a {ate}", de=de, ate=ate), {"font_size": 12}, 18),
            (
                t(
                    "Gerado em {dia} às {hora}, horário de Brasília",
                    dia=dia,
                    hora=f"{periodo.gerado_em:%H:%M}",
                ),
                {"font_color": Cor.SUAVE},
                18,
            ),
            ("", {"bottom": 5, "bottom_color": Cor.LARANJA}, 12),
        )
        for i, (texto, propriedades, altura) in enumerate(linhas):
            borda = {c: v for c, v in propriedades.items() if c.startswith("bottom")}
            vazio = novo(**fundo, **borda)
            for coluna in range(FIM + 1):
                self._aba.write_blank(self._linha, coluna, None, vazio)
            if texto:
                self._aba.write(self._linha, 4, texto, novo(**fundo, **propriedades))
            if i == 0:
                self._aba.insert_image(
                    self._linha,
                    PRIMEIRA,
                    str(LOGO),
                    {
                        "x_scale": ESCALA_DA_LOGO,
                        "y_scale": ESCALA_DA_LOGO,
                        "x_offset": 4,
                        "y_offset": 16,
                        "description": "HarborFlow",
                    },
                )
            self._avancar(altura)
        self._avancar(12)

    def aviso(self, titulo: str, texto: str) -> None:
        borda = {**self._caixa, "left_color": Cor.LARANJA}
        self._faixa(titulo, self._estilo.novo(bold=True, font_size=12, **borda))
        self._avancar(22)
        self._faixa(texto, self._estilo.novo(text_wrap=True, valign="top", **borda))
        self._avancar(16 * ceil(largura(texto) / LETRAS_POR_LINHA) + 6)
        self._avancar(10)

    def _secao(self, titulo: str) -> None:
        self._faixa(titulo, self._estilo.novo(bold=True, font_size=14, font_color=Cor.MARROM))
        self._avancar(24)

    def indicadores(self, resumo: Resumo) -> None:
        self._secao(self._t("Visão geral"))
        numeros = {
            self._t("Navios"): resumo.navios,
            **{
                self._t(nome): resumo.por_situacao[situacao]
                for situacao, nome in INDICADORES.items()
            },
        }
        separador = {**self._caixa, "left_color": Cor.BRANCO}
        rotulo = self._estilo.novo(font_color=Cor.SUAVE, valign="bottom", **separador)
        numero = self._estilo.novo(bold=True, font_size=22, num_format="#,##0", **separador)
        for conteudo, formato, altura in ((numeros, rotulo, 22), (numeros.values(), numero, 34)):
            for i, valor in enumerate(conteudo):
                coluna = PRIMEIRA + 2 * i
                self._faixa(valor, formato, coluna, coluna + 1)
            self._avancar(altura)
        self._avancar(12)

    def grafico(self, grafico: Chart) -> None:
        self._secao(self._t("Chegadas no período"))
        grafico.set_size({"width": LARGURA_DO_GRAFICO, "height": LINHAS_DO_GRAFICO * 20 - 10})
        self._aba.insert_chart(self._linha, PRIMEIRA, grafico, {"object_position": 1})
        self._linha += LINHAS_DO_GRAFICO

    def _titulos(self, *titulos: str) -> None:
        """A primeira coluna da tabela ocupa quatro; as outras, duas cada uma."""
        for i, titulo in enumerate(titulos):
            formato = self._estilo.cabecalho_numerico if i else self._estilo.cabecalho
            self._faixa(titulo, formato, *_colunas(i))
        self._avancar(20)

    def cargas(self, resumo: Resumo) -> None:
        self._secao(self._t("Tipos de carga"))
        t = self._t
        self._titulos(t("Carga"), t("Navios"), t("Participação"), t("Volume dos que já saíram"))
        primeira = self._linha
        for tipo, nome in CARGAS.items():
            navios = resumo.navios_por_carga[tipo]
            if not navios and resumo.sem_carga:
                # Pode haver navios deste tipo entre os que não têm a carga informada
                continue
            carga = t(nome)
            if tipo in resumo.com_estimativa:
                carga = t("{carga} (volume estimado)", carga=carga)
            self._faixa(carga, self._estilo.destaque, *_colunas(0))
            self._faixa(navios, self._estilo.inteiro, *_colunas(1))
            # O número fica em uma célula e a barra na outra, para um não cobrir o outro
            for coluna in _colunas(2):
                participacao = navios / resumo.navios
                self._aba.write(self._linha, coluna, participacao, self._estilo.porcentagem)
            if resumo.saidas_por_carga[tipo]:
                volume = self._estilo.volume[tipo]
                self._faixa(resumo.volume_por_carga[tipo], volume, *_colunas(3))
            else:
                self._faixa(t("Nenhum saiu"), self._estilo.ausente_numerico, *_colunas(3))
            self._avancar(20)
        if resumo.sem_carga:
            self._sem_carga(resumo)
        self._aba.conditional_format(
            primeira,
            _colunas(2)[1],
            self._linha - 1,
            _colunas(2)[1],
            {
                "type": "data_bar",
                "data_bar_2010": True,
                "bar_solid": True,
                "bar_only": True,
                "bar_direction": self._estilo.fim,
                "bar_color": Cor.LARANJA,
                "bar_border_color": Cor.LARANJA,
                "min_type": "num",
                "min_value": 0,
                "max_type": "num",
                "max_value": 1,
            },
        )
        self._avancar(12)

    def _sem_carga(self, resumo: Resumo) -> None:
        self._faixa(self._estilo.nao_informado, self._estilo.destaque, *_colunas(0))
        self._faixa(resumo.sem_carga, self._estilo.inteiro, *_colunas(1))
        for coluna in _colunas(2):
            participacao = resumo.sem_carga / resumo.navios
            self._aba.write(self._linha, coluna, participacao, self._estilo.porcentagem)
        self._faixa(self._estilo.nao_informado, self._estilo.ausente_numerico, *_colunas(3))
        self._avancar(20)

    def tempos(self, resumo: Resumo) -> None:
        self._secao(self._t("Tempos médios"))
        t = self._t
        self._titulos(t("Etapa"), t("Média (h)"), t("Navios medidos"), t("Do total"))
        for nome, media in (
            (t("Espera para atracar"), resumo.espera_para_atracar_h),
            (t("Tempo atracado"), resumo.atracado_h),
            (t("Estadia, da chegada à saída"), resumo.estadia_h),
        ):
            valor, formato = _media(media, t), self._estilo.decimal
            if media.valor is None:
                formato = self._estilo.ausente_numerico
            self._faixa(nome, self._estilo.destaque, *_colunas(0))
            self._faixa(valor, formato, *_colunas(1))
            self._faixa(media.quantidade, self._estilo.inteiro, *_colunas(2))
            self._faixa(media.quantidade / resumo.navios, self._estilo.porcentagem, *_colunas(3))
            self._avancar(20)
        self._avancar(12)

    def como_ler(self, *, estimou: bool, tem_historico: bool, sem_chegada: bool) -> None:
        self._secao(self._t("Como ler"))
        t = self._t
        notas = [
            t("Não informado: o porto não publicou o dado."),
            t("Célula vazia: a etapa ainda não aconteceu."),
            t(
                "As médias usam só os navios com os horários registrados. As do tempo atracado e "
                "da estadia contam só quem já saiu."
            ),
        ]
        if sem_chegada:
            notas.append(
                t(
                    "Sem a hora da chegada, o navio conta no dia em que atracou e fica fora das "
                    "médias de espera e de estadia."
                )
            )
        if estimou:
            notas.append(
                t(
                    "Estimado: o porto publica só o peso, e a quantidade de contêineres foi "
                    "calculada a partir dele."
                )
            )
        if tem_historico:
            notas.append(
                t(
                    "Dados históricos: Porto sem Papel, do Ministério de Portos e Aeroportos "
                    "(CC-BY), e Estatístico Aquaviário da ANTAQ."
                )
            )
        nota = self._estilo.novo(font_color=Cor.SUAVE, align=self._estilo.inicio)
        for texto in notas:
            self._faixa(texto, nota)
            self._avancar(17)


def _colunas(i: int) -> tuple[int, int]:
    return (PRIMEIRA, PRIMEIRA + 3) if i == 0 else (PRIMEIRA + 2 + 2 * i, PRIMEIRA + 3 + 2 * i)


def _media(media: Media, t: Tradutor) -> float | str:
    return t(SEM_REGISTRO) if media.valor is None else round(media.valor, 1)
