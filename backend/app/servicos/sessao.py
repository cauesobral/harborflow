import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from bson import ObjectId

from app.banco import Documento
from app.dominio.usuario import EventoDeAcesso, Perfil, normalizar_nome
from app.repositorios.acessos import RepositorioDeAcessos
from app.repositorios.usuarios import RepositorioDeUsuarios
from app.seguranca import (
    DURACAO_DA_SESSAO,
    criar_token,
    identificar_conta,
    ler_token,
    verificar_senha,
)
from app.servicos.erros import MuitasTentativas, NaoAutenticado, NaoEncontrado, SemPermissao

logger = logging.getLogger(__name__)

LIMITE_DE_FALHAS = 5
# Soma todas as contas: barra quem testa uma senha comum em muitos nomes. É maior porque
# várias pessoas podem dividir o mesmo endereço
LIMITE_DE_FALHAS_DO_IP = 30
JANELA_DE_FALHAS = timedelta(minutes=15)


@dataclass(frozen=True, slots=True)
class Origem:
    """De onde veio a requisição."""

    ip: str | None
    navegador: str | None


class ServicoDeSessao:
    def __init__(
        self, usuarios: RepositorioDeUsuarios, acessos: RepositorioDeAcessos, segredo: str
    ) -> None:
        self._usuarios = usuarios
        self._acessos = acessos
        self._segredo = segredo

    def entrar(
        self, nome: str, senha: str, origem: Origem, agora: datetime
    ) -> tuple[Documento, str]:
        """Confere a senha e devolve o usuário e o token da sessão."""
        nome_usuario = normalizar_nome(nome)
        usuario = self._usuarios.por_nome(nome_usuario)
        conta = identificar_conta(nome_usuario, self._segredo)
        acesso_id, confere = self._tentar(conta, usuario, senha, origem, agora)
        if usuario is None or not confere or not usuario["ativo"]:
            raise NaoAutenticado("Usuário ou senha incorretos.")

        self._acessos.confirmar_login(acesso_id)
        return usuario, criar_token(usuario["_id"], self._segredo, agora)

    def conferir_senha(
        self, usuario: Documento, senha: str, origem: Origem, agora: datetime
    ) -> None:
        """Pede a senha de novo a quem já entrou, com o mesmo limite de falhas do login."""
        # Pelo id, e não pelo nome: trocar de nome, que não pede senha, zeraria as falhas
        conta = identificar_conta(f"id:{usuario['_id']}", self._segredo)
        acesso_id, confere = self._tentar(conta, usuario, senha, origem, agora)
        if not confere:
            # Não é NaoAutenticado: o site encerraria a sessão
            raise SemPermissao("A senha atual está incorreta.")
        self._acessos.descartar(acesso_id)  # não foi um login

    def _tentar(
        self,
        conta: str,
        usuario: Documento | None,
        senha: str,
        origem: Origem,
        agora: datetime,
    ) -> tuple[ObjectId, bool]:
        """Confere a senha e devolve o acesso, ainda gravado como falha, e se ela está certa."""
        # Registrada como falha antes de conferir a senha: assim, pedidos simultâneos
        # não passam do limite
        acesso_id = self._registrar(EventoDeAcesso.FALHA, usuario, conta, origem, agora)
        desde = agora - JANELA_DE_FALHAS
        if (
            self._acessos.contar_falhas(conta, origem.ip, desde) > LIMITE_DE_FALHAS
            or self._acessos.contar_falhas_do_ip(origem.ip, desde) > LIMITE_DE_FALHAS_DO_IP
        ):
            self._acessos.descartar(acesso_id)
            logger.warning("Senha recusada por excesso de tentativas")
            raise MuitasTentativas("Muitas tentativas. Aguarde 15 minutos e tente de novo.")
        return acesso_id, verificar_senha(senha, usuario["senha_hash"] if usuario else None)

    def abrir(self, usuario: Documento, origem: Origem, agora: datetime) -> str:
        """Abre a sessão de quem acabou de criar a conta ou de redefinir a senha.

        Fica registrada como login, o que também zera as falhas de quem esqueceu a senha.
        """
        conta = identificar_conta(usuario["nome_usuario"], self._segredo)
        self._registrar(EventoDeAcesso.LOGIN, usuario, conta, origem, agora)
        return criar_token(usuario["_id"], self._segredo, agora)

    def entrar_como_visitante(self, agora: datetime) -> tuple[Documento, str]:
        """Abre a demonstração sem senha.

        A visita não vai para `acessos`: a rota é pública e permitiria encher o banco.
        """
        visitante = self._usuarios.visitante_ativo()
        if visitante is None:
            raise NaoEncontrado("A demonstração não está disponível no momento.")
        return visitante, criar_token(visitante["_id"], self._segredo, agora, visita=ObjectId())

    def usuario_do_token(self, token: str | None) -> Documento:
        """Recarrega o usuário do banco: desativar alguém ou trocar a senha vale na hora.

        Os campos `visita`, que só o visitante tem, e `sessao` não estão no banco: vêm do token.
        """
        sessao = ler_token(token, self._segredo) if token else None
        if sessao is not None:
            usuario = self._usuarios.por_id(sessao.usuario_id)
            if (
                usuario
                and usuario["ativo"]
                and sessao.emitida_em >= usuario["senha_definida_em"]
                # As visitas abertas antes de existir o campo precisam entrar de novo
                and (sessao.visita is not None) == (usuario["perfil"] == Perfil.VISITANTE)
                and not _encerrada(usuario, sessao.codigo)
            ):
                return {**usuario, "visita": sessao.visita, "sessao": sessao.codigo}
        raise NaoAutenticado("Entre para continuar.")

    def sair(self, usuario: Documento, origem: Origem, agora: datetime) -> None:
        """Registra a saída e recusa o token daqui em diante, mesmo que alguém o tenha copiado.

        A visita só é esquecida pelo navegador: não altera nada, e a conta é de todos.
        """
        if usuario["perfil"] == Perfil.VISITANTE:
            return
        if usuario["sessao"]:
            self._usuarios.encerrar_sessao(
                usuario["_id"], usuario["sessao"], agora, agora + DURACAO_DA_SESSAO
            )
        self._registrar(EventoDeAcesso.SAIDA, usuario, None, origem, agora)

    def _registrar(
        self,
        evento: EventoDeAcesso,
        usuario: Documento | None,
        conta: str | None,
        origem: Origem,
        agora: datetime,
    ) -> ObjectId:
        return self._acessos.registrar(
            {
                "usuario_id": usuario["_id"] if usuario else None,
                "conta": conta,
                "evento": evento,
                "ocorrido_em": agora,
                "ip": origem.ip,
                "navegador": origem.navegador,
            }
        )


def _encerrada(usuario: Documento, codigo: str | None) -> bool:
    return any(s["codigo"] == codigo for s in usuario.get("sessoes_encerradas", []))
