"""Envio de e-mail por SMTP, que serve ao Gmail, a outros provedores e ao Mailpit local."""

import logging
import smtplib
import ssl
from email.message import EmailMessage
from html import escape

from app.config import Config

logger = logging.getLogger(__name__)

TIMEOUT_S = 10


class FalhaNoEnvio(Exception):
    pass


class Correio:
    def __init__(
        self,
        servidor: str,
        porta: int,
        remetente: str,
        usuario: str | None = None,
        senha: str | None = None,
    ) -> None:
        self._servidor = servidor
        self._porta = porta
        self._remetente = remetente
        self._usuario = usuario
        self._senha = senha

    def enviar(self, destinatario: str, assunto: str, texto: str, da_direita: bool = False) -> None:
        mensagem = EmailMessage()
        mensagem["From"] = f"HarborFlow <{self._remetente}>"
        mensagem["To"] = destinatario
        mensagem["Subject"] = assunto
        mensagem.set_content(texto)
        if da_direita:
            # Texto puro não tem direção, e o árabe ficaria alinhado do lado errado
            mensagem.add_alternative(_em_html(texto), subtype="html")
        try:
            with self._conectar() as conexao:
                conexao.send_message(mensagem)
        except (smtplib.SMTPException, OSError) as erro:
            raise FalhaNoEnvio(type(erro).__name__) from erro

    def _conectar(self) -> smtplib.SMTP:
        if self._usuario is None or self._senha is None:
            return smtplib.SMTP(self._servidor, self._porta, timeout=TIMEOUT_S)
        conexao = smtplib.SMTP_SSL(
            self._servidor, self._porta, timeout=TIMEOUT_S, context=ssl.create_default_context()
        )
        try:
            conexao.login(self._usuario, self._senha)
        except BaseException:
            conexao.close()
            raise
        return conexao


def _em_html(texto: str) -> str:
    paragrafos = []
    for paragrafo in texto.strip().split("\n\n"):
        seguro = escape(paragrafo)
        if paragrafo.startswith(("http://", "https://")):
            seguro = f'<a href="{seguro}" dir="ltr">{seguro}</a>'
        paragrafos.append(f"<p>{seguro}</p>")
    return f'<div dir="rtl">{"".join(paragrafos)}</div>'


def criar_correio(config: Config) -> Correio | None:
    """Devolve None quando o SMTP não está configurado por completo."""
    usuario, senha = config.smtp_usuario, config.smtp_senha
    remetente = config.smtp_remetente or usuario
    if config.smtp_servidor is None:
        return None
    if remetente is None or (usuario is None) != (senha is None):
        logger.warning("E-mail desligado: faltam variáveis SMTP_*")
        return None
    return Correio(
        config.smtp_servidor,
        config.smtp_porta,
        remetente,
        usuario,
        senha.get_secret_value() if senha else None,
    )
