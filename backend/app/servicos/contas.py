"""Cadastro pelo site e recuperação de senha, abertos a quem não está conectado."""

import logging
from datetime import datetime, timedelta

from app.banco import Documento
from app.colecoes import VALIDADE_DA_RECUPERACAO_S, VALIDADE_DO_CADASTRO_S
from app.dominio.usuario import Perfil
from app.integracoes.correio import Correio, FalhaNoEnvio
from app.mensagens import Tradutor
from app.repositorios.cadastros import RepositorioDeCadastros
from app.repositorios.recuperacoes import RepositorioDeRecuperacoes
from app.repositorios.usuarios import RepositorioDeUsuarios
from app.seguranca import gerar_codigo, resumir_codigo
from app.servicos.erros import DadosInvalidos, Indisponivel
from app.servicos.robos import ProtecaoContraRobos
from app.servicos.usuarios import ServicoDeUsuarios

logger = logging.getLogger(__name__)

VALIDADE = timedelta(seconds=VALIDADE_DA_RECUPERACAO_S)
VALIDADE_DO_CADASTRO = timedelta(seconds=VALIDADE_DO_CADASTRO_S)
PEDIDOS_POR_HORA = 3
JANELA_DOS_PEDIDOS = timedelta(hours=1)


def _mensagem(t: Tradutor, nome: str, link: str) -> str:
    paragrafos = (
        t("Olá, {nome}.", nome=nome),
        t(
            "Recebemos um pedido para trocar a senha da sua conta no HarborFlow. "
            "Para escolher outra, abra:"
        ),
        link,
        t(
            "O link vale por 1 hora e só pode ser usado uma vez. Seu nome de usuário é {nome}.",
            nome=nome,
        ),
        t("Se não foi você, ignore este e-mail: sua senha continua a mesma."),
    )
    return "\n\n".join(paragrafos) + "\n"


def _mensagem_do_cadastro(t: Tradutor, link: str) -> str:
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


def _mensagem_de_conta_existente(t: Tradutor, nome: str, link: str) -> str:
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


class ServicoDeContas:
    def __init__(
        self,
        servico_de_usuarios: ServicoDeUsuarios,
        usuarios: RepositorioDeUsuarios,
        cadastros: RepositorioDeCadastros,
        recuperacoes: RepositorioDeRecuperacoes,
        robos: ProtecaoContraRobos,
        correio: Correio | None,
        site_url: str,
    ) -> None:
        self._servico_de_usuarios = servico_de_usuarios
        self._usuarios = usuarios
        self._cadastros = cadastros
        self._recuperacoes = recuperacoes
        self._robos = robos
        self._correio = correio
        self._site_url = site_url.rstrip("/")

    @property
    def aceita_cadastro(self) -> bool:
        """Precisa do e-mail, para enviar o link, e da proteção contra robôs, por ser pública."""
        return self._robos.chave_do_site is not None and self._correio is not None

    @property
    def aceita_recuperacao(self) -> bool:
        return self.aceita_cadastro

    def pedir_cadastro(
        self,
        email: str,
        recaptcha: str | None,
        ip: str | None,
        agora: datetime,
        idioma: str | None = None,
    ) -> None:
        """Envia o link que cria a conta ou, se o e-mail já tiver uma, um aviso.

        Só quem lê a caixa de entrada sabe qual dos dois foi. Os dois caminhos fazem o mesmo
        trabalho, para que nem o tempo nem uma falha no envio revelem a diferença.
        """
        if not self.aceita_cadastro or self._correio is None:
            raise Indisponivel("O cadastro não está disponível no momento.")
        self._robos.conferir(recaptcha, ip, tolerar_queda=False)
        usuario = self._usuarios.por_email(email)

        codigo = gerar_codigo()
        # Gravado antes de contar, como na recuperação. Se já houver conta, o código não é enviado
        cadastro_id = self._cadastros.inserir(
            {"email": email, "token_hash": resumir_codigo(codigo), "criada_em": agora}
        )
        if self._cadastros.contar(email, agora - JANELA_DOS_PEDIDOS) > PEDIDOS_POR_HORA:
            self._cadastros.descartar(cadastro_id)
            logger.warning("Cadastro ignorado por excesso de pedidos")
            return

        t = Tradutor(idioma)
        if usuario is None:
            assunto = t("Confirme seu e-mail no HarborFlow")
            texto = _mensagem_do_cadastro(t, f"{self._site_url}/confirmar-cadastro#{codigo}")
        else:
            assunto = t("Você já tem uma conta no HarborFlow")
            texto = _mensagem_de_conta_existente(
                t, usuario["nome_usuario"], f"{self._site_url}/login"
            )
        try:
            self._correio.enviar(email, assunto, texto, da_direita=t.da_direita)
        except FalhaNoEnvio as erro:
            self._cadastros.descartar(cadastro_id)
            logger.error("E-mail de cadastro não enviado: %s", erro)
            raise Indisponivel(
                "Não foi possível enviar o e-mail. Tente de novo em instantes."
            ) from erro

    def confirmar_cadastro(self, codigo: str, nome: str, senha: str, agora: datetime) -> Documento:
        """Cria uma conta que só consulta. Um administrador pode torná-la operadora depois."""
        pedido = self._cadastros.por_codigo(resumir_codigo(codigo), agora - VALIDADE_DO_CADASTRO)
        if pedido is None:
            raise DadosInvalidos("Este link expirou ou já foi usado. Peça outro.")
        # Se o nome já existir, o link continua valendo para tentar outro. Em um clique duplo,
        # o índice único do e-mail impede a segunda conta
        usuario = self._servico_de_usuarios.criar(
            nome, senha, Perfil.CONSULTA, None, agora, email=pedido["email"]
        )
        self._cadastros.descartar_do_email(pedido["email"])
        return usuario

    def pedir_recuperacao(
        self,
        email: str,
        recaptcha: str | None,
        ip: str | None,
        agora: datetime,
        idioma: str | None = None,
    ) -> None:
        """Envia o link, se o e-mail for de uma conta ativa. Quem pede não fica sabendo se é."""
        if not self.aceita_recuperacao or self._correio is None:
            raise Indisponivel("A recuperação de senha não está disponível no momento.")
        self._robos.conferir(recaptcha, ip, tolerar_queda=False)
        usuario = self._usuarios.por_email(email)
        if usuario is None or not usuario["ativo"]:
            return

        codigo = gerar_codigo()
        # Gravado antes de contar, para que pedidos simultâneos não passem do limite
        recuperacao_id = self._recuperacoes.inserir(
            {
                "usuario_id": usuario["_id"],
                "email": email,
                "token_hash": resumir_codigo(codigo),
                "criada_em": agora,
            }
        )
        if self._recuperacoes.contar(usuario["_id"], agora - VALIDADE) > PEDIDOS_POR_HORA:
            self._recuperacoes.descartar(recuperacao_id)
            logger.warning("Recuperação de senha ignorada por excesso de pedidos")
            return

        # Depois do #, o código não vai para os registros do servidor nem para o Referer
        link = f"{self._site_url}/nova-senha#{codigo}"
        t = Tradutor(idioma)
        texto = _mensagem(t, usuario["nome_usuario"], link)
        try:
            self._correio.enviar(
                email, t("Troca de senha do HarborFlow"), texto, da_direita=t.da_direita
            )
        except FalhaNoEnvio as erro:
            self._recuperacoes.descartar(recuperacao_id)
            logger.error("E-mail de recuperação não enviado: %s", erro)

    def redefinir_senha(self, codigo: str, senha: str, agora: datetime) -> Documento:
        """Troca a senha com o código do e-mail e encerra as sessões abertas."""
        pedido = self._recuperacoes.consumir(resumir_codigo(codigo), agora - VALIDADE)
        usuario = self._usuarios.por_id(pedido["usuario_id"]) if pedido else None
        if (
            pedido is None
            or usuario is None
            or not usuario["ativo"]
            # O link perde a validade se o e-mail ou a senha mudarem depois do pedido
            or usuario.get("email") != pedido["email"]
            or usuario["senha_definida_em"] > pedido["criada_em"]
        ):
            raise DadosInvalidos("Este link expirou ou já foi usado. Peça outro.")
        alterado = self._servico_de_usuarios.redefinir_senha(
            usuario["_id"],
            senha,
            agora,
            # O e-mail trocado nas configurações e o das contas antigas não são confirmados: quem
            # pôs o de outra pessoa continuaria entrando pelo próprio Google depois que ela
            # recuperasse a conta. Para ligar de novo, basta a senha.
            # Quem nunca teve senha não pôde trocar o e-mail, que é o do próprio Google
            desligar_google=usuario["senha_hash"] is not None,
        )
        self._recuperacoes.descartar_do_usuario(usuario["_id"])
        return alterado
