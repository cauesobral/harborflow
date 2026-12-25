"""Entrar com o Google: acha, liga ou cria a conta de quem o Google identificou."""

import logging
import re
import secrets
from datetime import datetime

from app.banco import Documento
from app.dominio.usuario import Perfil
from app.integracoes.google import (
    CredencialInvalida,
    Google,
    GoogleIndisponivel,
    IdentidadeDoGoogle,
)
from app.repositorios.usuarios import RepositorioDeUsuarios
from app.servicos.erros import (
    Conflito,
    DadosInvalidos,
    Indisponivel,
    NaoAutenticado,
    SemPermissao,
)
from app.servicos.sessao import Origem, ServicoDeSessao
from app.servicos.usuarios import ServicoDeUsuarios

logger = logging.getLogger(__name__)

TENTATIVAS_DE_NOME = 5


def sugerir_nome(email: str) -> str:
    """Nome de usuário a partir do e-mail, dentro das regras do cadastro."""
    nome = re.sub(r"[^a-z0-9._-]", "", email.split("@")[0].split("+")[0].lower())[:30]
    return nome if len(nome) >= 3 else "usuario"


class ServicoDoGoogle:
    def __init__(
        self,
        google: Google | None,
        usuarios: RepositorioDeUsuarios,
        servico_de_usuarios: ServicoDeUsuarios,
        sessoes: ServicoDeSessao,
    ) -> None:
        self._google = google
        self._usuarios = usuarios
        self._servico_de_usuarios = servico_de_usuarios
        self._sessoes = sessoes

    @property
    def cliente_id(self) -> str | None:
        return self._google.cliente_id if self._google else None

    def entrar(
        self, credencial: str, senha: str | None, origem: Origem, agora: datetime
    ) -> tuple[Documento, str]:
        """Devolve o usuário e o token da sessão.

        Lança `Conflito` se o e-mail já for de uma conta ainda não ligada ao Google: o site
        então pede a senha dela e chama de novo.
        """
        identidade = self._identificar(credencial)
        usuario = self._usuarios.por_google_id(identidade.id)
        if usuario is None:
            existente = self._usuarios.por_email(identidade.email)
            # Em um clique duplo, o outro pedido pode ter criado a conta entre as duas consultas
            if existente is not None and existente.get("google_id") != identidade.id:
                return self._ligar(existente, identidade, senha, origem, agora)
            usuario = existente or self._criar(identidade, agora)
        if not usuario["ativo"]:
            raise SemPermissao("Sua conta está desativada. Fale com um administrador.")
        return usuario, self._sessoes.abrir(usuario, origem, agora)

    def _identificar(self, credencial: str) -> IdentidadeDoGoogle:
        if self._google is None:
            raise Indisponivel("A entrada com o Google não está disponível no momento.")
        try:
            return self._google.identificar(credencial)
        except GoogleIndisponivel as erro:
            logger.error("Chaves do Google indisponíveis: %s", erro)
            raise Indisponivel(
                "Não foi possível falar com o Google. Tente de novo em instantes."
            ) from erro
        except CredencialInvalida as erro:
            logger.warning("Credencial do Google recusada: %s", erro)
            raise NaoAutenticado(
                "Não foi possível confirmar sua conta do Google. Tente de novo."
            ) from erro

    def _ligar(
        self,
        usuario: Documento,
        identidade: IdentidadeDoGoogle,
        senha: str | None,
        origem: Origem,
        agora: datetime,
    ) -> tuple[Documento, str]:
        """Exige a senha da conta que já existe.

        O e-mail das contas antigas e o informado por um administrador não foram confirmados. Sem
        a senha, quem tivesse posto o e-mail de outra pessoa passaria a dividir a conta com ela.
        """
        if usuario.get("google_id"):
            raise DadosInvalidos("Este e-mail já está ligado a outra conta do Google.")
        if senha is None:
            raise Conflito(
                "Já existe uma conta com o e-mail {email}. "
                "Informe a senha dela uma vez para passar a entrar com o Google.",
                email=identidade.email,
            )
        # Com o mesmo limite de falhas do login comum
        usuario, token = self._sessoes.entrar(usuario["nome_usuario"], senha, origem, agora)
        self._usuarios.alterar(usuario["_id"], {"google_id": identidade.id})
        return usuario, token

    def _criar(self, identidade: IdentidadeDoGoogle, agora: datetime) -> Documento:
        """Cria uma conta sem senha e só para consulta, como a do cadastro pelo site."""
        nome = sugerir_nome(identidade.email)
        for tentativa in range(TENTATIVAS_DE_NOME):
            sufixo = f"-{secrets.randbelow(9000) + 1000}" if tentativa else ""
            try:
                return self._servico_de_usuarios.criar(
                    nome + sufixo,
                    None,
                    Perfil.CONSULTA,
                    None,
                    agora,
                    email=identidade.email,
                    google_id=identidade.id,
                )
            except Conflito:
                # Um clique duplo cria a conta no outro pedido
                criada = self._usuarios.por_google_id(identidade.id)
                if criada is not None:
                    return criada
        raise Conflito("Não foi possível criar a conta. Tente de novo.")
