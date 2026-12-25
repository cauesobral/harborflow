from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter

from app.dependencias import Importacoes, PortoVisivel
from app.esquemas.importacao import ImportacaoSaida

rotas = APIRouter(prefix="/portos/{porto_id}/importacao", tags=["importação"])


@rotas.post("", response_model=ImportacaoSaida)
def atualizar_navios(porto: PortoVisivel, importacoes: Importacoes) -> Any:
    """Busca os navios esperados na lista do porto, no máximo uma vez por hora.

    O site chama ao ser aberto, porque a Vercel não mantém uma tarefa de hora em hora de graça.
    Quem só consulta também pode chamar: os dados vêm do porto, não de quem pede.
    """
    return importacoes.atualizar(porto["_id"], datetime.now(UTC))
