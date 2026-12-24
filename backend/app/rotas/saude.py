import logging

from fastapi import APIRouter, Response, status
from pymongo.errors import PyMongoError

from app.banco import Banco
from app.esquemas.saude import SaudeSaida

logger = logging.getLogger(__name__)

rotas = APIRouter(tags=["saúde"])


@rotas.get("/saude", responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": SaudeSaida}})
def verificar_saude(banco: Banco, resposta: Response) -> SaudeSaida:
    """Informa se a API está no ar e consegue falar com o banco."""
    try:
        banco.command("ping")
    except PyMongoError as erro:
        logger.warning("MongoDB indisponível: %s", type(erro).__name__)
        resposta.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return SaudeSaida(banco="indisponivel")
    return SaudeSaida(banco="ok")
