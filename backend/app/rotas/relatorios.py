from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Response, status
from fastapi.responses import StreamingResponse

from app.dependencias import (
    PortoVisivel,
    ProcessaNaApi,
    Relatorios,
    SolicitanteAtual,
)
from app.esquemas.comum import IdRecebido
from app.esquemas.relatorios import (
    RelatorioEntrada,
    RelatorioSaida,
    RelatoriosSaida,
    VistosEntrada,
)
from app.mensagens import IdiomaPedido, traduzir

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PARTE = 256 * 1024

rotas = APIRouter(tags=["relatórios"])
do_porto = APIRouter(prefix="/portos/{porto_id}/relatorios")


@do_porto.post("", response_model=RelatorioSaida, status_code=status.HTTP_202_ACCEPTED)
def pedir_relatorio(
    entrada: RelatorioEntrada,
    porto: PortoVisivel,
    solicitante: SolicitanteAtual,
    relatorios: Relatorios,
    idioma: IdiomaPedido,
) -> Any:
    """Põe na fila uma planilha com os navios que chegaram no período, no idioma da tela."""
    return relatorios.pedir(porto, entrada.de, entrada.ate, solicitante, datetime.now(UTC), idioma)


@rotas.get("/relatorios", response_model=RelatoriosSaida)
def listar_relatorios(
    solicitante: SolicitanteAtual, relatorios: Relatorios, idioma: IdiomaPedido
) -> Any:
    """Os últimos relatórios de quem está conectado, de todos os portos."""
    listados = relatorios.listar(solicitante)
    for relatorio in listados:
        if motivo := relatorio.get("motivo_da_falha"):
            relatorio["motivo_da_falha"] = traduzir(motivo, idioma)
    return {"disponivel": relatorios.disponivel, "relatorios": listados}


@rotas.post("/relatorios/vistos", status_code=status.HTTP_204_NO_CONTENT)
def marcar_vistos(
    entrada: VistosEntrada, solicitante: SolicitanteAtual, relatorios: Relatorios
) -> None:
    """Tira os relatórios da contagem de notificações."""
    relatorios.marcar_vistos(solicitante, entrada.ids)


@rotas.post("/relatorios/processar", status_code=status.HTTP_204_NO_CONTENT)
def processar_relatorios(
    solicitante: SolicitanteAtual, relatorios: Relatorios, processa_na_api: ProcessaNaApi
) -> None:
    """Na Vercel, consome a fila até esvaziar. Onde há consumidores ligados, não faz nada."""
    if processa_na_api:
        relatorios.processar(solicitante, datetime.now(UTC))


@rotas.get(
    "/relatorios/{relatorio_id}/arquivo",
    response_class=Response,
    responses={status.HTTP_200_OK: {"content": {XLSX: {}}}},
)
def baixar_relatorio(
    relatorio_id: IdRecebido, solicitante: SolicitanteAtual, relatorios: Relatorios
) -> Response:
    nome, arquivo = relatorios.arquivo(solicitante, relatorio_id)
    cabecalhos = {"Content-Disposition": f'attachment; filename="{nome}"'}
    # A Vercel recusa respostas inteiras acima de 4,5 MB, mas não as enviadas em partes
    partes = (arquivo[i : i + PARTE] for i in range(0, len(arquivo), PARTE))
    return StreamingResponse(partes, media_type=XLSX, headers=cabecalhos)


rotas.include_router(do_porto)
