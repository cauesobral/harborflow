from typing import Any

from fastapi import APIRouter, Depends

from app.dependencias import PortoPermitido, Portos, UsuarioAtual, administrador_atual
from app.dominio.usuario import Perfil
from app.esquemas.operacao import ConfiguracaoEntrada, PortoSaida

rotas = APIRouter(prefix="/portos", tags=["portos"])


@rotas.get("", response_model=list[PortoSaida])
def listar_portos(usuario: UsuarioAtual, portos: Portos) -> Any:
    """Portos que o usuário pode acessar."""
    todos = portos.listar()
    if usuario["perfil"] == Perfil.ADMINISTRADOR:
        return todos
    return [porto for porto in todos if porto["_id"] == usuario["porto_id"]]


@rotas.patch(
    "/{porto_id}/configuracao",
    response_model=PortoSaida,
    dependencies=[Depends(administrador_atual)],
)
def configurar_porto(entrada: ConfiguracaoEntrada, porto: PortoPermitido, portos: Portos) -> Any:
    """Altera os limites de alerta e a política padrão."""
    campos = entrada.model_dump(exclude_none=True)
    return portos.alterar(porto["_id"], campos) if campos else porto
