from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter

from app.dependencias import Alertas, PortoPermitido
from app.esquemas.alertas import AlertasSaida

rotas = APIRouter(prefix="/portos/{porto_id}/alertas", tags=["alertas"])


@rotas.get("", response_model=AlertasSaida)
def ver_alertas(porto: PortoPermitido, alertas: Alertas) -> Any:
    """Problemas das próximas 48 horas: berço ocupado, calado acima do limite e chegada mudada."""
    return alertas.listar(porto, datetime.now(UTC))
