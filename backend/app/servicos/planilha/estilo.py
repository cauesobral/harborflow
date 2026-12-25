"""Cores, textos e formatos comuns às abas da planilha. As cores são as do site."""

from datetime import date
from enum import StrEnum
from typing import Any
from unicodedata import east_asian_width
from zoneinfo import ZoneInfo

from xlsxwriter import Workbook
from xlsxwriter.format import Format

from app.dominio.escala import SituacaoDaEscala, TipoCarga
from app.mensagens import Tradutor

FUSO = ZoneInfo("America/Sao_Paulo")

NAO_INFORMADO = "Não informado"
SEM_REGISTRO = "Sem registro"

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

UNIDADES = {tipo: "unidades" if tipo == TipoCarga.CONTEINERES else "t" for tipo in TipoCarga}


def dia_por_extenso(dia: date, t: Tradutor) -> str:
    return f"{dia:%Y/%m/%d}" if t.idioma == "zh" else f"{dia:%d/%m/%Y}"


def dia_e_mes(dia: date, t: Tradutor) -> str:
    return f"{dia:%m/%d}" if t.idioma == "zh" else f"{dia:%d/%m}"


def largura(texto: str) -> int:
    """Quantas letras comuns o texto ocupa. Um ideograma ocupa duas."""
    return sum(2 if east_asian_width(letra) in "WF" else 1 for letra in texto)


class Cor(StrEnum):
    MARROM = "#4B240F"
    LARANJA = "#CA581D"
    CREME = "#FDF7EB"
    TINTA = "#2F1A0E"
    SUAVE = "#6D5648"
    LINHA = "#E6DAD0"
    AGUA = "#CFE3E8"
    ERRO = "#A3231B"
    ERRO_CLARO = "#F8E4E2"
    BRANCO = "#FFFFFF"


CORES_DA_SITUACAO = {
    SituacaoDaEscala.NA_FILA: (Cor.CREME, Cor.TINTA),
    SituacaoDaEscala.ATRACADA: (Cor.AGUA, Cor.TINTA),
    SituacaoDaEscala.CONCLUIDA: (Cor.LINHA, Cor.TINTA),
    SituacaoDaEscala.CANCELADA: (Cor.ERRO_CLARO, Cor.ERRO),
}


class Estilo:
    """Cria os formatos na pasta. O Excel guarda cada um uma vez só, então são reaproveitados."""

    def __init__(self, pasta: Workbook, t: Tradutor) -> None:
        self._pasta = pasta
        self.t = t
        self.nao_informado = t(NAO_INFORMADO)
        # Em árabe, o Excel inverte as colunas e as bordas, mas não o alinhamento
        self.inicio, self.fim = ("right", "left") if t.da_direita else ("left", "right")
        linha = {"bottom": 1, "bottom_color": Cor.LINHA}
        no_inicio = {"align": self.inicio, "indent": 1}
        no_fim = {"align": self.fim, "indent": 1}
        titulo = {"bold": True, "font_color": Cor.BRANCO, "bg_color": Cor.MARROM}
        data = "yyyy/mm/dd hh:mm" if t.idioma == "zh" else "dd/mm/yyyy hh:mm"
        ausente = {"italic": True, "font_color": Cor.SUAVE}
        self.cabecalho = self.novo(**titulo, **no_inicio)
        self.cabecalho_numerico = self.novo(**titulo, **no_fim)
        # Deixa livre o canto da seta do filtro
        self.cabecalho_com_filtro = self.novo(**titulo, align=self.fim, indent=2)
        # Um nome em letras latinas alinhado à direita perderia o começo se não coubesse
        nome = {**no_inicio, **linha, "shrink": t.da_direita}
        self.texto = self.novo(**nome)
        self.destaque = self.novo(bold=True, **nome)
        self.inteiro = self.novo(num_format="#,##0", **no_fim, **linha)
        self.decimal = self.novo(num_format="#,##0.0", **no_fim, **linha)
        self.porcentagem = self.novo(num_format="0%", **no_fim, **linha)
        self.data = self.novo(num_format=data, **no_inicio, **linha)
        self.ausente = self.novo(**ausente, **no_inicio, **linha)
        self.ausente_numerico = self.novo(**ausente, **no_fim, **linha)
        # A unidade faz parte do formato, e a célula continua sendo um número
        self.volume = {
            tipo: self.novo(num_format=f'#,##0 "{t(unidade)}"', **no_fim, **linha)
            for tipo, unidade in UNIDADES.items()
        }
        self.situacoes = {
            t(SITUACOES[situacao]): self.novo(
                bold=True, align="center", bg_color=fundo, font_color=letra, **linha
            )
            for situacao, (fundo, letra) in CORES_DA_SITUACAO.items()
        }

    def novo(self, **propriedades: Any) -> Format:
        comuns: dict[str, Any] = {"valign": "vcenter", "font_color": Cor.TINTA}
        if self.t.da_direita:
            comuns["reading_order"] = 2
        return self._pasta.add_format(comuns | propriedades)
