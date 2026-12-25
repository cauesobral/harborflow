"""As mensagens da API, a planilha e o e-mail no idioma da tela.

O código guarda a mensagem em português, que também é a chave das traduções. O que muda a cada
erro, como o nome de um navio, fica em `{chaves}` e nunca é traduzido.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header

from app.mensagens.arabe import ARABE
from app.mensagens.chines import CHINES
from app.mensagens.espanhol import ESPANHOL
from app.mensagens.ingles import INGLES

TRADUCOES: dict[str, Mapping[str, str]] = {
    "en": INGLES,
    "es": ESPANHOL,
    "zh": CHINES,
    "ar": ARABE,
}


def idioma_pedido(aceitos: str | None) -> str | None:
    """O idioma do cabeçalho Accept-Language, ou None para o português.

    O site manda um só. Nos navegadores que mandam uma lista, vale o primeiro.
    """
    primeiro = (aceitos or "").split(",")[0].split(";")[0]
    codigo = primeiro.split("-")[0].strip().lower()
    return codigo if codigo in TRADUCOES else None


def _idioma_do_cabecalho(
    accept_language: Annotated[str | None, Header(include_in_schema=False)] = None,
) -> str | None:
    return idioma_pedido(accept_language)


IdiomaPedido = Annotated[str | None, Depends(_idioma_do_cabecalho)]


def traduzir(
    mensagem: str, idioma: str | None = None, valores: Mapping[str, object] | None = None
) -> str:
    """Sem tradução, a mensagem sai em português: é melhor do que não explicar o erro."""
    textos = TRADUCOES.get(idioma or "", {})
    if not valores:
        return textos.get(mensagem, mensagem)
    # Uma tupla traz nomes do próprio sistema, como os dos órgãos, que também são traduzidos
    prontos = {
        nome: ", ".join(textos.get(item, item) for item in valor)
        if isinstance(valor, tuple)
        else valor
        for nome, valor in valores.items()
    }
    return textos.get(mensagem, mensagem).format(**prontos)


@dataclass(frozen=True, slots=True)
class Tradutor:
    """Para textos longos, como a planilha: `t("Chegadas de {de} a {ate}", de=..., ate=...)`."""

    idioma: str | None = None

    def __call__(self, mensagem: str, **valores: object) -> str:
        return traduzir(mensagem, self.idioma, valores)

    @property
    def da_direita(self) -> bool:
        """Se o idioma se lê da direita para a esquerda."""
        return self.idioma == "ar"
