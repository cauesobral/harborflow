from typing import Any

from fastapi import APIRouter, Depends, status

from app.dependencias import Bercos, PortoPermitido, administrador_atual
from app.esquemas.comum import IdRecebido
from app.esquemas.operacao import BercoAlteracao, BercoComEscala, BercoEntrada, BercoSaida

rotas = APIRouter(prefix="/portos/{porto_id}/bercos", tags=["berços"])
so_administrador = [Depends(administrador_atual)]


@rotas.get("", response_model=list[BercoComEscala])
def listar_bercos(porto: PortoPermitido, bercos: Bercos) -> Any:
    return bercos.listar(porto["_id"])


@rotas.post(
    "",
    response_model=BercoSaida,
    status_code=status.HTTP_201_CREATED,
    dependencies=so_administrador,
)
def criar_berco(entrada: BercoEntrada, porto: PortoPermitido, bercos: Bercos) -> Any:
    return bercos.criar(porto["_id"], _documento(entrada))


@rotas.patch("/{berco_id}", response_model=BercoSaida, dependencies=so_administrador)
def alterar_berco(
    berco_id: IdRecebido, entrada: BercoAlteracao, porto: PortoPermitido, bercos: Bercos
) -> Any:
    return bercos.alterar(porto["_id"], berco_id, _documento(entrada))


@rotas.delete("/{berco_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=so_administrador)
def excluir_berco(berco_id: IdRecebido, porto: PortoPermitido, bercos: Bercos) -> None:
    """Exclui um berço que nunca foi usado. Com histórico, use a manutenção."""
    bercos.excluir(porto["_id"], berco_id)


def _documento(entrada: BercoEntrada | BercoAlteracao) -> dict[str, Any]:
    campos = entrada.model_dump(exclude_none=True)
    for limite in ("comprimento_max_m", "calado_max_m"):
        if limite in entrada.model_fields_set:
            campos[limite] = getattr(entrada, limite)  # nulo retira o limite do berço
    if "tipos_carga" in campos:
        campos["tipos_carga"] = sorted(campos["tipos_carga"])
    return campos
