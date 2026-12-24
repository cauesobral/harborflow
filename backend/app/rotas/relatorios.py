from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Response, status
from fastapi.responses import StreamingResponse

from app.dependencias import (
    OperadorAtual,
    PortoPermitido,
    ProcessaNaApi,
    Relatorios,
    UsuarioAtual,
)
from app.esquemas.comum import IdRecebido
from app.esquemas.relatorios import (
    RelatorioEntrada,
    RelatorioSaida,
    RelatoriosSaida,
    VistosEntrada,
)

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PARTE = 256 * 1024

rotas = APIRouter(tags=["relatórios"])
do_porto = APIRouter(prefix="/portos/{porto_id}/relatorios")


@do_porto.post("", response_model=RelatorioSaida, status_code=status.HTTP_202_ACCEPTED)
def pedir_relatorio(
    entrada: RelatorioEntrada, porto: PortoPermitido, usuario: UsuarioAtual, relatorios: Relatorios
) -> Any:
    """Põe na fila uma planilha com os navios que chegaram no período."""
    return relatorios.pedir(porto, entrada.de, entrada.ate, usuario["_id"], datetime.now(UTC))


@rotas.get("/relatorios", response_model=RelatoriosSaida)
def listar_relatorios(usuario: UsuarioAtual, relatorios: Relatorios) -> Any:
    """Os últimos relatórios de quem está conectado, de todos os portos."""
    return {
        "disponivel": relatorios.disponivel,
        "relatorios": relatorios.listar(usuario["_id"]),
    }


@rotas.post("/relatorios/vistos", status_code=status.HTTP_204_NO_CONTENT)
def marcar_vistos(entrada: VistosEntrada, usuario: OperadorAtual, relatorios: Relatorios) -> None:
    """Tira os relatórios da contagem de notificações."""
    relatorios.marcar_vistos(usuario["_id"], entrada.ids)


@rotas.post("/relatorios/processar", status_code=status.HTTP_204_NO_CONTENT)
def processar_relatorios(
    _: OperadorAtual, relatorios: Relatorios, processa_na_api: ProcessaNaApi
) -> None:
    """Na Vercel, consome a fila até esvaziar. Onde há consumidores ligados, não faz nada."""
    if processa_na_api:
        relatorios.processar()


@rotas.get(
    "/relatorios/{relatorio_id}/arquivo",
    response_class=Response,
    responses={status.HTTP_200_OK: {"content": {XLSX: {}}}},
)
def baixar_relatorio(
    relatorio_id: IdRecebido, usuario: UsuarioAtual, relatorios: Relatorios
) -> Response:
    nome, arquivo = relatorios.arquivo(usuario["_id"], relatorio_id)
    cabecalhos = {"Content-Disposition": f'attachment; filename="{nome}"'}
    # A Vercel recusa respostas inteiras acima de 4,5 MB, mas não as enviadas em partes
    partes = (arquivo[i : i + PARTE] for i in range(0, len(arquivo), PARTE))
    return StreamingResponse(partes, media_type=XLSX, headers=cabecalhos)


rotas.include_router(do_porto)
