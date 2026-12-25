"""O que cada pessoa faz na própria conta: dados, senha, foto e exclusão."""

from datetime import datetime

from pymongo.errors import DuplicateKeyError

from app.banco import Documento
from app.dominio.usuario import Perfil, normalizar_nome
from app.repositorios.fotos import RepositorioDeFotos
from app.repositorios.recuperacoes import RepositorioDeRecuperacoes
from app.repositorios.relatorios import RepositorioDeRelatorios
from app.repositorios.usuarios import RepositorioDeUsuarios
from app.servicos.erros import Conflito, DadosInvalidos, NaoAutenticado, NaoEncontrado, SemPermissao
from app.servicos.sessao import Origem, ServicoDeSessao
from app.servicos.usuarios import ServicoDeUsuarios

INICIO_DE_JPEG = b"\xff\xd8\xff"


class ServicoDaPropriaConta:
    def __init__(
        self,
        usuarios: RepositorioDeUsuarios,
        fotos: RepositorioDeFotos,
        recuperacoes: RepositorioDeRecuperacoes,
        relatorios: RepositorioDeRelatorios,
        servico_de_usuarios: ServicoDeUsuarios,
        sessoes: ServicoDeSessao,
    ) -> None:
        self._usuarios = usuarios
        self._fotos = fotos
        self._recuperacoes = recuperacoes
        self._relatorios = relatorios
        self._servico_de_usuarios = servico_de_usuarios
        self._sessoes = sessoes

    def alterar_dados(
        self,
        usuario: Documento,
        nome: str | None,
        email: str | None,
        senha_atual: str | None,
        origem: Origem,
        agora: datetime,
    ) -> Documento:
        """Altera os campos informados. Trocar o e-mail exige a senha, porque é por ele que
        se recupera a conta."""
        campos: Documento = {}
        if nome is not None:
            campos["nome_usuario"] = normalizar_nome(nome)
        if email is not None and email != usuario.get("email"):
            self._exigir_senha(usuario, senha_atual, origem, agora)
            campos["email"] = email
        if not campos:
            return usuario
        try:
            return self._gravar(usuario, campos)
        except DuplicateKeyError as erro:
            # Não diz qual dos dois, para não confirmar a um estranho que um e-mail tem conta
            raise Conflito("Este nome de usuário ou e-mail já está em uso.") from erro

    def trocar_senha(
        self, usuario: Documento, senha_atual: str, nova: str, origem: Origem, agora: datetime
    ) -> Documento:
        """Encerra todas as sessões, inclusive a atual: quem chama precisa abrir outra."""
        self._exigir_senha(usuario, senha_atual, origem, agora)
        return self._servico_de_usuarios.redefinir_senha(usuario["_id"], nova, agora)

    def foto(self, usuario: Documento) -> bytes:
        imagem = self._fotos.do_usuario(usuario["_id"])
        if imagem is None:
            raise NaoEncontrado("Sua conta não tem foto.")
        return imagem

    def trocar_foto(self, usuario: Documento, imagem: bytes, agora: datetime) -> Documento:
        if not imagem.startswith(INICIO_DE_JPEG):
            raise DadosInvalidos("A foto precisa estar no formato JPEG.")
        self._fotos.gravar(usuario["_id"], imagem, agora)
        try:
            return self._gravar(usuario, {"foto_em": agora})
        except NaoAutenticado:
            # A conta foi excluída em outra aba entre as duas gravações
            self._fotos.apagar(usuario["_id"])
            raise

    def remover_foto(self, usuario: Documento) -> Documento:
        self._fotos.apagar(usuario["_id"])
        return self._gravar(usuario, {"foto_em": None})

    def excluir(
        self, usuario: Documento, confirmacao: str, origem: Origem, agora: datetime
    ) -> None:
        """Apaga a conta, a foto e os relatórios.

        `confirmacao` é a senha ou, em quem só entra com o Google, o nome de usuário. Os acessos
        somem sozinhos em 90 dias, e a operação continua no histórico do porto.
        """
        if usuario["senha_hash"] is not None:
            self._sessoes.conferir_senha(usuario, confirmacao, origem, agora)
        elif normalizar_nome(confirmacao) != usuario["nome_usuario"]:
            raise SemPermissao("O nome de usuário não confere.")
        if usuario["perfil"] == Perfil.ADMINISTRADOR and not self._usuarios.ha_outro_administrador(
            usuario["_id"]
        ):
            raise Conflito(
                "Você é o único administrador. Antes de excluir sua conta, dê esse perfil a outra."
            )
        usuario_id = usuario["_id"]
        # A foto primeiro: é a única que o banco não apagaria sozinho se algo falhasse no meio
        self._fotos.apagar(usuario_id)
        self._usuarios.excluir(usuario_id)
        self._recuperacoes.descartar_do_usuario(usuario_id)
        self._relatorios.descartar_do_usuario(usuario_id)

    def _exigir_senha(
        self, usuario: Documento, senha: str | None, origem: Origem, agora: datetime
    ) -> None:
        """Sem ela, quem achasse o site aberto no computador de outra pessoa tomaria a conta."""
        if usuario["senha_hash"] is None:
            raise Conflito(
                "Sua conta ainda não tem senha. Saia e use “Esqueci a senha” para criar uma."
            )
        if senha is None:
            raise DadosInvalidos("Informe a senha atual.")
        self._sessoes.conferir_senha(usuario, senha, origem, agora)

    def _gravar(self, usuario: Documento, campos: Documento) -> Documento:
        alterado = self._usuarios.alterar(usuario["_id"], campos)
        if alterado is None:
            raise NaoAutenticado("Entre para continuar.")
        return alterado
