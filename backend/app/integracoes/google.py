"""Entrar com o Google: confere o token de identidade que o botão do Google entrega ao site.

Só usa o ID do cliente, que é público. Como a API não consulta dados da conta do Google,
não há chave secreta.
"""

import logging
from dataclasses import dataclass

import jwt

from app.config import Config
from app.dominio.usuario import normalizar_email

logger = logging.getLogger(__name__)

URL_DAS_CHAVES = "https://www.googleapis.com/oauth2/v3/certs"
EMISSORES = ["https://accounts.google.com", "accounts.google.com"]
CAMPOS_EXIGIDOS = ["sub", "email", "aud", "iss", "iat", "exp"]
TOLERANCIA_DO_RELOGIO_S = 10


class GoogleIndisponivel(Exception):
    pass


class CredencialInvalida(Exception):
    pass


@dataclass(frozen=True, slots=True)
class IdentidadeDoGoogle:
    id: str  # nunca muda nem é reaproveitado, ao contrário do e-mail
    email: str


class Google:
    def __init__(self, cliente_id: str) -> None:
        self.cliente_id = cliente_id
        # Guarda as chaves públicas e as busca de novo quando o Google as troca
        self._chaves = jwt.PyJWKClient(URL_DAS_CHAVES, lifespan=3600, timeout=5)

    def identificar(self, credencial: str) -> IdentidadeDoGoogle:
        try:
            dados = jwt.decode(
                credencial,
                self._chaves.get_signing_key_from_jwt(credencial),
                algorithms=["RS256"],
                audience=self.cliente_id,
                issuer=EMISSORES,
                leeway=TOLERANCIA_DO_RELOGIO_S,
                options={"require": CAMPOS_EXIGIDOS},
            )
        except jwt.PyJWKClientConnectionError as erro:
            raise GoogleIndisponivel(type(erro).__name__) from erro
        except jwt.PyJWTError as erro:
            raise CredencialInvalida(type(erro).__name__) from erro
        if dados.get("email_verified") is not True:
            raise CredencialInvalida("e-mail não confirmado")
        return IdentidadeDoGoogle(dados["sub"], normalizar_email(dados["email"]))


def criar_google(config: Config) -> Google | None:
    """Devolve None quando o ID do cliente não está configurado."""
    return Google(config.google_cliente_id) if config.google_cliente_id else None
