"""Erros de negócio. A tradução para status HTTP fica em `app/rotas/erros.py`."""

from app.mensagens import traduzir


class ErroDeNegocio(Exception):
    """A mensagem fica em português, com o que varia em `{chaves}`, para poder ser traduzida.

    Toda mensagem nova precisa entrar também em `app/mensagens/`; um teste confere.
    """

    def __init__(self, mensagem: str, **valores: object) -> None:
        super().__init__(traduzir(mensagem, valores=valores))
        self.mensagem = mensagem
        self.valores = valores


class NaoAutenticado(ErroDeNegocio):
    pass


class SemPermissao(ErroDeNegocio):
    pass


class MuitasTentativas(ErroDeNegocio):
    pass


class NaoEncontrado(ErroDeNegocio):
    pass


class Conflito(ErroDeNegocio):
    pass


class DadosInvalidos(ErroDeNegocio):
    pass


class Indisponivel(ErroDeNegocio):
    pass
