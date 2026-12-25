"""Links que confirmam um e-mail, no cadastro pelo site e na troca do e-mail de uma conta."""

import logging
from datetime import datetime, timedelta

from app.banco import Documento
from app.colecoes import VALIDADE_DO_CADASTRO_S
from app.integracoes.correio import Correio, FalhaNoEnvio
from app.mensagens import Tradutor
from app.repositorios.cadastros import RepositorioDeCadastros
from app.repositorios.usuarios import RepositorioDeUsuarios
from app.seguranca import gerar_codigo, resumir_codigo
from app.servicos.erros import Indisponivel, MuitasTentativas

logger = logging.getLogger(__name__)

VALIDADE = timedelta(seconds=VALIDADE_DO_CADASTRO_S)
PEDIDOS_POR_HORA = 3
JANELA_DOS_PEDIDOS = timedelta(hours=1)


def _do_cadastro(t: Tradutor, link: str) -> str:
    paragrafos = (
        t("Olá."),
        t(
            "Recebemos um pedido para criar uma conta no HarborFlow com este e-mail. "
            "Para confirmar o endereço e escolher seu nome de usuário e sua senha, abra:"
        ),
        link,
        t("O link vale por 24 horas e só pode ser usado uma vez."),
        t("Se não foi você, ignore este e-mail: nenhuma conta será criada."),
    )
    return "\n\n".join(paragrafos) + "\n"


def _de_quem_ja_tem_conta(t: Tradutor, nome: str, link: str) -> str:
    paragrafos = (
        t("Olá, {nome}.", nome=nome),
        t(
            "Recebemos um pedido para criar uma conta no HarborFlow com este e-mail, mas você "
            "já tem uma. Seu nome de usuário é {nome}. Para entrar ou trocar a senha, abra:",
            nome=nome,
        ),
        link,
        t("Se não foi você, ignore este e-mail: nada mudou na sua conta."),
    )
    return "\n\n".join(paragrafos) + "\n"


def _da_troca(t: Tradutor, nome: str, link: str) -> str:
    paragrafos = (
        t("Olá."),
        t(
            "Recebemos um pedido para usar este e-mail na conta {nome} do HarborFlow. "
            "Para confirmar, entre nessa conta e abra:",
            nome=nome,
        ),
        link,
        t("O link vale por 24 horas e só pode ser usado uma vez."),
        t("Se não foi você, ignore este e-mail: ele não será usado."),
    )
    return "\n\n".join(paragrafos) + "\n"


def _da_troca_repetida(t: Tradutor, nome: str) -> str:
    paragrafos = (
        t("Olá, {nome}.", nome=nome),
        t(
            "Recebemos um pedido para usar este e-mail em outra conta do HarborFlow, mas ele já é "
            "da sua. Seu nome de usuário é {nome}. Para usá-lo na outra, troque antes o desta.",
            nome=nome,
        ),
        t("Se não foi você, ignore este e-mail: nada mudou na sua conta."),
    )
    return "\n\n".join(paragrafos) + "\n"


class ConfirmacaoDeEmail:
    def __init__(
        self,
        usuarios: RepositorioDeUsuarios,
        cadastros: RepositorioDeCadastros,
        correio: Correio | None,
        site_url: str,
    ) -> None:
        self._usuarios = usuarios
        self._cadastros = cadastros
        self._correio = correio
        self._site_url = site_url.rstrip("/")

    @property
    def disponivel(self) -> bool:
        return self._correio is not None

    def pedir(
        self, email: str, agora: datetime, idioma: str | None, conta: Documento | None = None
    ) -> None:
        """Envia o link ou, se o e-mail já for de outra conta, um aviso. `conta` é a de quem
        troca o e-mail; sem ela, é um cadastro.

        Só quem lê a caixa de entrada sabe qual dos dois foi. Os dois caminhos fazem o mesmo
        trabalho, para que nem o tempo nem uma falha no envio revelem a diferença.
        """
        if self._correio is None:
            raise Indisponivel("O envio de e-mails não está disponível no momento.")
        dono = self._usuarios.por_email(email)

        codigo = gerar_codigo()
        pedido: Documento = {
            "email": email,
            "token_hash": resumir_codigo(codigo),
            "criada_em": agora,
        }
        if conta is not None:
            pedido["usuario_id"] = conta["_id"]
        # Gravado antes de contar, para que pedidos simultâneos não passem do limite. Se o e-mail
        # já tiver dono, o código não é enviado a ninguém
        pedido_id = self._cadastros.inserir(pedido)
        desde = agora - JANELA_DOS_PEDIDOS
        if (
            conta is not None
            and self._cadastros.contar_do_usuario(conta["_id"], desde) > PEDIDOS_POR_HORA
        ):
            self._cadastros.descartar(pedido_id)
            raise MuitasTentativas("Você pediu muitos links. Aguarde uma hora e tente de novo.")
        if self._cadastros.contar(email, desde) > PEDIDOS_POR_HORA:
            self._cadastros.descartar(pedido_id)
            logger.warning("Confirmação de e-mail ignorada por excesso de pedidos")
            return

        t = Tradutor(idioma)
        assunto, texto = self._redigir(t, codigo, dono, conta)
        try:
            self._correio.enviar(email, assunto, texto, da_direita=t.da_direita)
        except FalhaNoEnvio as erro:
            self._cadastros.descartar(pedido_id)
            logger.error("E-mail de confirmação não enviado: %s", erro)
            raise Indisponivel(
                "Não foi possível enviar o e-mail. Tente de novo em instantes."
            ) from erro

    def pedido(self, codigo: str, agora: datetime) -> Documento | None:
        """O pedido do link, se ainda valer. O da troca de e-mail traz o `usuario_id`."""
        return self._cadastros.por_codigo(resumir_codigo(codigo), agora - VALIDADE)

    def concluir(self, pedido: Documento) -> None:
        """Descarta todos os links do e-mail, que agora tem dono."""
        self._cadastros.descartar_do_email(pedido["email"])

    def _redigir(
        self, t: Tradutor, codigo: str, dono: Documento | None, conta: Documento | None
    ) -> tuple[str, str]:
        if dono is not None:
            nome = dono["nome_usuario"]
            texto = (
                _de_quem_ja_tem_conta(t, nome, f"{self._site_url}/login")
                if conta is None
                else _da_troca_repetida(t, nome)
            )
            return t("Você já tem uma conta no HarborFlow"), texto
        # Depois do #, o código não vai para os registros do servidor nem para o Referer
        texto = (
            _do_cadastro(t, f"{self._site_url}/confirmar-cadastro#{codigo}")
            if conta is None
            else _da_troca(t, conta["nome_usuario"], f"{self._site_url}/confirmar-email#{codigo}")
        )
        return t("Confirme seu e-mail no HarborFlow"), texto
