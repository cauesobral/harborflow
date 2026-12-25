"""Senhas em Argon2 e sessão em JWT."""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from bson import ObjectId
from bson.errors import InvalidId
from pwdlib import PasswordHash

ALGORITMO = "HS256"
DURACAO_DA_SESSAO = timedelta(hours=8)

_argon2 = PasswordHash.recommended()
# Comparado quando o usuário não existe, para que a resposta demore o mesmo tempo
_HASH_FICTICIO = _argon2.hash("usuario-inexistente")


def gerar_hash(senha: str) -> str:
    return _argon2.hash(senha)


def verificar_senha(senha: str, senha_hash: str | None) -> bool:
    confere = _argon2.verify(senha, senha_hash or _HASH_FICTICIO)
    return confere and senha_hash is not None


def identificar_conta(nome_usuario: str, segredo: str) -> str:
    """Código que agrupa as tentativas de um mesmo nome sem revelar o que foi digitado."""
    return hmac.new(segredo.encode(), f"conta:{nome_usuario}".encode(), hashlib.sha256).hexdigest()


def gerar_codigo() -> str:
    """Código aleatório para o link de recuperação de senha."""
    return secrets.token_urlsafe(32)


def resumir_codigo(codigo: str) -> str:
    """Forma gravada no banco. O código já é aleatório e longo, então não precisa do Argon2."""
    return hashlib.sha256(codigo.encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class SessaoLida:
    usuario_id: ObjectId
    emitida_em: datetime
    visita: ObjectId | None  # separa os visitantes, que usam todos a mesma conta
    codigo: str | None  # permite encerrar só esta; os tokens antigos não têm


def criar_token(
    usuario_id: ObjectId, segredo: str, agora: datetime, visita: ObjectId | None = None
) -> str:
    dados = {
        "sub": str(usuario_id),
        "iat": agora,
        "exp": agora + DURACAO_DA_SESSAO,
        "jti": secrets.token_urlsafe(16),
    }
    if visita:
        dados["visita"] = str(visita)
    return jwt.encode(dados, segredo, ALGORITMO)


def ler_token(token: str, segredo: str) -> SessaoLida | None:
    """Devolve None se o token for inválido ou tiver expirado."""
    try:
        dados = jwt.decode(
            token, segredo, algorithms=[ALGORITMO], options={"require": ["sub", "iat", "exp"]}
        )
        visita = dados.get("visita")
        return SessaoLida(
            usuario_id=ObjectId(dados["sub"]),
            emitida_em=datetime.fromtimestamp(dados["iat"], UTC),
            visita=ObjectId(visita) if visita else None,
            codigo=dados.get("jti"),
        )
    except (jwt.InvalidTokenError, InvalidId):
        return None
