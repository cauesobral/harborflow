from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.mensagens import idioma_pedido, traduzir
from app.servicos.erros import (
    Conflito,
    DadosInvalidos,
    ErroDeNegocio,
    Indisponivel,
    MuitasTentativas,
    NaoAutenticado,
    NaoEncontrado,
    SemPermissao,
)

STATUS: dict[type[ErroDeNegocio], int] = {
    NaoAutenticado: status.HTTP_401_UNAUTHORIZED,
    SemPermissao: status.HTTP_403_FORBIDDEN,
    NaoEncontrado: status.HTTP_404_NOT_FOUND,
    Conflito: status.HTTP_409_CONFLICT,
    DadosInvalidos: status.HTTP_422_UNPROCESSABLE_CONTENT,
    MuitasTentativas: status.HTTP_429_TOO_MANY_REQUESTS,
    Indisponivel: status.HTTP_503_SERVICE_UNAVAILABLE,
}


def _erro_de_negocio(pedido: Request, erro: ErroDeNegocio) -> JSONResponse:
    idioma = idioma_pedido(pedido.headers.get("accept-language"))
    detalhe = traduzir(erro.mensagem, idioma, erro.valores)
    return JSONResponse({"detail": detalhe}, STATUS[type(erro)])


def _entrada_invalida(_: Request, erro: RequestValidationError) -> JSONResponse:
    # O FastAPI devolveria também o valor recebido, que pode ser uma senha
    detalhes = [{campo: e[campo] for campo in ("loc", "msg", "type")} for e in erro.errors()]
    return JSONResponse(
        {"detail": jsonable_encoder(detalhes)}, status.HTTP_422_UNPROCESSABLE_CONTENT
    )


def registrar_erros(app: FastAPI) -> None:
    app.exception_handler(ErroDeNegocio)(_erro_de_negocio)
    app.exception_handler(RequestValidationError)(_entrada_invalida)
