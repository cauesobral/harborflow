from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Response, status

from app.dependencias import Contas, EntradaPeloGoogle, OrigemDaRequisicao, Robos, Sessoes
from app.esquemas.usuarios import (
    CadastroEntrada,
    ConfirmacaoEntrada,
    ContaSaida,
    LinkDaSenhaEntrada,
    NovaSenhaEntrada,
    OpcoesDeAcesso,
    RecuperacaoEntrada,
)
from app.mensagens import IdiomaPedido
from app.rotas.sessao import gravar_cookie

rotas = APIRouter(prefix="/contas", tags=["contas"])


@rotas.get("/opcoes")
def ver_opcoes(contas: Contas, robos: Robos, google: EntradaPeloGoogle) -> OpcoesDeAcesso:
    """Diz o que a tela de login pode oferecer e se ela exige o reCAPTCHA."""
    return OpcoesDeAcesso(
        recaptcha_chave=robos.chave_do_site,
        google_cliente_id=google.cliente_id,
        cadastro=contas.aceita_cadastro,
        recuperacao=contas.aceita_recuperacao,
    )


@rotas.post("", status_code=status.HTTP_202_ACCEPTED)
def pedir_cadastro(
    entrada: CadastroEntrada,
    contas: Contas,
    origem: OrigemDaRequisicao,
    idioma: IdiomaPedido,
) -> None:
    """Envia o link de confirmação. A resposta é a mesma quando o e-mail já tem conta."""
    contas.pedir_cadastro(entrada.email, entrada.recaptcha, origem.ip, datetime.now(UTC), idioma)


@rotas.post("/confirmacao", response_model=ContaSaida, status_code=status.HTTP_201_CREATED)
def confirmar_cadastro(
    entrada: ConfirmacaoEntrada,
    contas: Contas,
    sessoes: Sessoes,
    origem: OrigemDaRequisicao,
    resposta: Response,
) -> Any:
    """Cria uma conta só para consulta com o código do e-mail e já abre a sessão."""
    agora = datetime.now(UTC)
    usuario = contas.confirmar_cadastro(
        entrada.token.get_secret_value(),
        entrada.nome_usuario,
        entrada.senha.get_secret_value(),
        agora,
    )
    gravar_cookie(resposta, sessoes.abrir(usuario, origem, agora))
    return usuario


@rotas.post("/recuperacao", status_code=status.HTTP_202_ACCEPTED)
def pedir_recuperacao(
    entrada: RecuperacaoEntrada,
    contas: Contas,
    origem: OrigemDaRequisicao,
    idioma: IdiomaPedido,
) -> None:
    """Envia o link de troca de senha. A resposta é a mesma quando o e-mail não tem conta."""
    contas.pedir_recuperacao(entrada.email, entrada.recaptcha, origem.ip, datetime.now(UTC), idioma)


@rotas.post("/nova-senha/conferencia", status_code=status.HTTP_204_NO_CONTENT)
def conferir_link_da_senha(entrada: LinkDaSenhaEntrada, contas: Contas) -> None:
    """Diz se o link do e-mail ainda vale, sem gastá-lo. Se não vale, responde 422."""
    contas.conferir_link_da_senha(entrada.token.get_secret_value(), datetime.now(UTC))


@rotas.post("/nova-senha", response_model=ContaSaida)
def definir_nova_senha(
    entrada: NovaSenhaEntrada,
    contas: Contas,
    sessoes: Sessoes,
    origem: OrigemDaRequisicao,
    resposta: Response,
) -> Any:
    """Troca a senha com o código recebido por e-mail e já abre a sessão."""
    agora = datetime.now(UTC)
    usuario = contas.redefinir_senha(
        entrada.token.get_secret_value(), entrada.senha.get_secret_value(), agora
    )
    gravar_cookie(resposta, sessoes.abrir(usuario, origem, agora))
    return usuario
