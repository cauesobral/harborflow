from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Response, status

from app.dependencias import (
    COOKIE_DA_SESSAO,
    EntradaPeloGoogle,
    OrigemDaRequisicao,
    Robos,
    Sessoes,
    UsuarioAtual,
)
from app.esquemas.usuarios import ContaSaida, CredenciaisEntrada, GoogleEntrada
from app.seguranca import DURACAO_DA_SESSAO

# Strict: o navegador não envia o cookie em pedidos vindos de outros sites (CSRF).
# Os navegadores aceitam Secure também em http://localhost.
ATRIBUTOS_DO_COOKIE: dict[str, Any] = {
    "key": COOKIE_DA_SESSAO,
    "path": "/api",
    "httponly": True,
    "secure": True,
    "samesite": "strict",
}

rotas = APIRouter(prefix="/sessao", tags=["sessão"])


@rotas.post("", response_model=ContaSaida)
def entrar(
    credenciais: CredenciaisEntrada,
    sessoes: Sessoes,
    robos: Robos,
    origem: OrigemDaRequisicao,
    resposta: Response,
) -> Any:
    """Confere a senha e grava o cookie da sessão, válido por 8 horas."""
    # Se o Google estiver fora do ar, o limite de falhas ainda protege o login
    robos.conferir(credenciais.recaptcha, origem.ip, tolerar_queda=True)
    usuario, token = sessoes.entrar(
        credenciais.nome_usuario,
        credenciais.senha.get_secret_value(),
        origem,
        datetime.now(UTC),
    )
    gravar_cookie(resposta, token)
    return usuario


@rotas.post("/google", response_model=ContaSaida)
def entrar_com_google(
    entrada: GoogleEntrada,
    google: EntradaPeloGoogle,
    origem: OrigemDaRequisicao,
    resposta: Response,
) -> Any:
    """Entra com a conta do Google. Na primeira vez, cria uma conta só para consulta.

    Responde 409 se o e-mail já tiver conta: repita o pedido com a senha dela para ligá-la.
    """
    usuario, token = google.entrar(
        entrada.credencial.get_secret_value(),
        entrada.senha.get_secret_value() if entrada.senha else None,
        origem,
        datetime.now(UTC),
    )
    gravar_cookie(resposta, token)
    return usuario


@rotas.post("/visitante", response_model=ContaSaida)
def entrar_como_visitante(sessoes: Sessoes, resposta: Response) -> Any:
    """Abre a demonstração, sem senha e só para consulta."""
    usuario, token = sessoes.entrar_como_visitante(datetime.now(UTC))
    gravar_cookie(resposta, token)
    return usuario


@rotas.get("", response_model=ContaSaida)
def ver_sessao(usuario: UsuarioAtual) -> Any:
    """Informa quem está conectado."""
    return usuario


@rotas.delete("", status_code=status.HTTP_204_NO_CONTENT)
def sair(
    usuario: UsuarioAtual, sessoes: Sessoes, origem: OrigemDaRequisicao, resposta: Response
) -> None:
    """Registra a saída e apaga o cookie."""
    sessoes.sair(usuario, origem, datetime.now(UTC))
    apagar_cookie(resposta)


def apagar_cookie(resposta: Response) -> None:
    resposta.delete_cookie(**ATRIBUTOS_DO_COOKIE)


def gravar_cookie(resposta: Response, token: str) -> None:
    resposta.set_cookie(
        value=token, max_age=int(DURACAO_DA_SESSAO.total_seconds()), **ATRIBUTOS_DO_COOKIE
    )
