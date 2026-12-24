from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, status

from app.dependencias import Operacao, PortoPermitido, UsuarioAtual
from app.dominio.escala import SituacaoDaEscala
from app.dominio.politicas import NomeDaPolitica
from app.esquemas.comum import IdRecebido, Limite, Pagina
from app.esquemas.operacao import (
    AtracacaoEntrada,
    EscalaAlteracao,
    EscalaEntrada,
    EscalaNaFila,
    EscalaSaida,
    PainelSaida,
    TurnoSaida,
)

rotas = APIRouter(prefix="/portos/{porto_id}", tags=["operação"])


@rotas.get("/painel", response_model=PainelSaida)
def ver_painel(porto: PortoPermitido, operacao: Operacao) -> Any:
    """Clima, maré, fila na ordem da política padrão, berços e próxima atracação sugerida."""
    return operacao.painel(porto, datetime.now(UTC))


@rotas.get("/fila", response_model=list[EscalaNaFila])
def ver_fila(
    porto: PortoPermitido, operacao: Operacao, politica: NomeDaPolitica | None = None
) -> Any:
    """Prévia da fila com outra política, sem mudar a configuração do porto."""
    politica = politica or NomeDaPolitica(porto["politica_padrao"])
    return operacao.fila(porto, politica, datetime.now(UTC))


@rotas.get("/escalas", response_model=list[EscalaSaida])
def listar_escalas(
    porto: PortoPermitido,
    operacao: Operacao,
    situacao: SituacaoDaEscala = SituacaoDaEscala.NA_FILA,
    pagina: Pagina = 1,
    limite: Limite = 50,
) -> Any:
    return operacao.listar(porto["_id"], situacao, (pagina - 1) * limite, limite)


@rotas.post("/escalas", response_model=EscalaSaida, status_code=status.HTTP_201_CREATED)
def incluir_na_fila(entrada: EscalaEntrada, porto: PortoPermitido, operacao: Operacao) -> Any:
    return operacao.incluir_na_fila(porto["_id"], entrada.model_dump(), datetime.now(UTC))


@rotas.patch("/escalas/{escala_id}", response_model=EscalaSaida)
def alterar_escala(
    escala_id: IdRecebido, entrada: EscalaAlteracao, porto: PortoPermitido, operacao: Operacao
) -> Any:
    """Altera ou cancela um navio que ainda está na fila."""
    return operacao.alterar_na_fila(porto["_id"], escala_id, entrada.model_dump(exclude_none=True))


@rotas.post("/atracacoes", response_model=EscalaSaida, status_code=status.HTTP_201_CREATED)
def atracar(
    entrada: AtracacaoEntrada, porto: PortoPermitido, usuario: UsuarioAtual, operacao: Operacao
) -> Any:
    """Atraca um navio da fila.

    Responde 409 se o berço estiver ocupado ou se o clima ou a maré impedirem.
    """
    return operacao.atracar(
        porto,
        entrada.escala_id,
        entrada.berco_id,
        entrada.politica,
        usuario["_id"],
        datetime.now(UTC),
    )


@rotas.post("/atracacoes/{escala_id}/liberacao", response_model=EscalaSaida)
def liberar_berco(escala_id: IdRecebido, porto: PortoPermitido, operacao: Operacao) -> Any:
    return operacao.liberar(porto["_id"], escala_id, datetime.now(UTC))


@rotas.post("/turnos", response_model=TurnoSaida)
def avancar_turno(porto: PortoPermitido, operacao: Operacao) -> TurnoSaida:
    """Libera todos os berços ocupados do porto."""
    return TurnoSaida(bercos_liberados=operacao.avancar_turno(porto["_id"], datetime.now(UTC)))


@rotas.get("/historico", response_model=list[EscalaSaida])
def ver_historico(
    porto: PortoPermitido, operacao: Operacao, pagina: Pagina = 1, limite: Limite = 50
) -> Any:
    """Operações concluídas, das mais recentes para as mais antigas."""
    return operacao.historico(porto["_id"], (pagina - 1) * limite, limite)
