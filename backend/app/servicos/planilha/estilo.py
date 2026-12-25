"""Cores, textos e formatos comuns às abas da planilha. As cores são as do site."""

from enum import StrEnum
from typing import Any
from zoneinfo import ZoneInfo

from xlsxwriter import Workbook
from xlsxwriter.format import Format

from app.dominio.escala import SituacaoDaEscala, TipoCarga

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

    def __init__(self, pasta: Workbook) -> None:
        self._pasta = pasta
        linha = {"bottom": 1, "bottom_color": Cor.LINHA}
        esquerda = {"align": "left", "indent": 1}
        direita = {"align": "right", "indent": 1}
        titulo = {"bold": True, "font_color": Cor.BRANCO, "bg_color": Cor.MARROM}
        ausente = {"italic": True, "font_color": Cor.SUAVE}
        self.cabecalho = self.novo(**titulo, **esquerda)
        self.cabecalho_numerico = self.novo(**titulo, **direita)
        # Deixa livre o canto da seta do filtro
        self.cabecalho_com_filtro = self.novo(**titulo, align="right", indent=2)
        self.texto = self.novo(**esquerda, **linha)
        self.destaque = self.novo(bold=True, **esquerda, **linha)
        self.inteiro = self.novo(num_format="#,##0", **direita, **linha)
        self.decimal = self.novo(num_format="#,##0.0", **direita, **linha)
        self.porcentagem = self.novo(num_format="0%", **direita, **linha)
        self.data = self.novo(num_format="dd/mm/yyyy hh:mm", **esquerda, **linha)
        self.ausente = self.novo(**ausente, **esquerda, **linha)
        self.ausente_numerico = self.novo(**ausente, **direita, **linha)
        # A unidade faz parte do formato, e a célula continua sendo um número
        self.volume = {
            tipo: self.novo(num_format=f'#,##0 "{unidade}"', **direita, **linha)
            for tipo, unidade in UNIDADES.items()
        }
        self.situacoes = {
            SITUACOES[situacao]: self.novo(
                bold=True, align="center", bg_color=fundo, font_color=letra, **linha
            )
            for situacao, (fundo, letra) in CORES_DA_SITUACAO.items()
        }

    def novo(self, **propriedades: Any) -> Format:
        return self._pasta.add_format(
            {"valign": "vcenter", "font_color": Cor.TINTA, **propriedades}
        )
