"""Importação dos navios que os portos publicam.

`viagens` reconhece a escala de cada anúncio, `mudanca` decide o que gravar, e `servico` busca as
listas e grava. As duas primeiras não acessam o banco nem a rede.
"""

from app.servicos.importacao.servico import ServicoDeImportacao

__all__ = ["ServicoDeImportacao"]
