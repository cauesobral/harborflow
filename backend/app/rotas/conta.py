"""A conta de quem está conectado. As rotas públicas, como o cadastro, ficam em `contas.py`."""

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Response, status

from app.dependencias import ContaAlteravel, OrigemDaRequisicao, PropriaConta, Sessoes
from app.esquemas.usuarios import (
    ConfirmacaoDaTrocaEntrada,
    ContaAlteracao,
    ContaSaida,
    ExclusaoEntrada,
    FotoEntrada,
    TrocaDeEmailEntrada,
    TrocaDeSenhaEntrada,
)
from app.mensagens import IdiomaPedido
from app.rotas.sessao import apagar_cookie, gravar_cookie

rotas = APIRouter(prefix="/conta", tags=["minha conta"])


@rotas.patch("", response_model=ContaSaida)
def alterar_nome(entrada: ContaAlteracao, usuario: ContaAlteravel, conta: PropriaConta) -> Any:
    return conta.alterar_nome(usuario, entrada.nome_usuario)


@rotas.post("/email", status_code=status.HTTP_202_ACCEPTED)
def pedir_troca_de_email(
    entrada: TrocaDeEmailEntrada,
    usuario: ContaAlteravel,
    conta: PropriaConta,
    origem: OrigemDaRequisicao,
    idioma: IdiomaPedido,
) -> None:
    """Envia um link ao novo e-mail. A resposta é a mesma quando ele já é de outra conta."""
    conta.pedir_troca_de_email(
        usuario,
        entrada.email,
        entrada.senha_atual.get_secret_value(),
        origem,
        datetime.now(UTC),
        idioma,
    )


@rotas.post("/email/confirmacao", response_model=ContaSaida)
def confirmar_troca_de_email(
    entrada: ConfirmacaoDaTrocaEntrada, usuario: ContaAlteravel, conta: PropriaConta
) -> Any:
    """Troca o e-mail com o código do link, que só vale na conta que o pediu."""
    return conta.confirmar_troca_de_email(
        usuario, entrada.token.get_secret_value(), datetime.now(UTC)
    )


@rotas.put("/senha", response_model=ContaSaida)
def trocar_senha(
    entrada: TrocaDeSenhaEntrada,
    usuario: ContaAlteravel,
    conta: PropriaConta,
    sessoes: Sessoes,
    origem: OrigemDaRequisicao,
    resposta: Response,
) -> Any:
    """Troca a senha, encerra as outras sessões e mantém esta."""
    agora = datetime.now(UTC)
    alterado = conta.trocar_senha(
        usuario,
        entrada.senha_atual.get_secret_value(),
        entrada.senha_nova.get_secret_value(),
        origem,
        agora,
    )
    gravar_cookie(resposta, sessoes.abrir(alterado, origem, agora))
    return alterado


@rotas.get("/foto", response_class=Response, responses={200: {"content": {"image/jpeg": {}}}})
def ver_foto(usuario: ContaAlteravel, conta: PropriaConta) -> Response:
    """A foto de quem está conectado. Só a própria pessoa a vê."""
    return Response(
        conta.foto(usuario),
        media_type="image/jpeg",
        # O site muda o endereço quando a foto muda
        headers={"Cache-Control": "private, max-age=86400"},
    )


@rotas.put("/foto", response_model=ContaSaida)
def trocar_foto(entrada: FotoEntrada, usuario: ContaAlteravel, conta: PropriaConta) -> Any:
    """Recebe a foto já reduzida pelo site."""
    return conta.trocar_foto(usuario, entrada.imagem, datetime.now(UTC))


@rotas.delete("/foto", response_model=ContaSaida)
def remover_foto(usuario: ContaAlteravel, conta: PropriaConta) -> Any:
    return conta.remover_foto(usuario)


# POST, e não DELETE, porque a senha vai no corpo, e um DELETE com corpo pode ser barrado no caminho
@rotas.post("/exclusao", status_code=status.HTTP_204_NO_CONTENT)
def excluir_conta(
    entrada: ExclusaoEntrada,
    usuario: ContaAlteravel,
    conta: PropriaConta,
    origem: OrigemDaRequisicao,
    resposta: Response,
) -> None:
    """Exclui a conta de vez e encerra a sessão."""
    conta.excluir(usuario, entrada.confirmacao.get_secret_value(), origem, datetime.now(UTC))
    apagar_cookie(resposta)
