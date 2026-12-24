"""Erros de negócio. A tradução para status HTTP fica em `app/rotas/erros.py`."""


class ErroDeNegocio(Exception):
    pass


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
