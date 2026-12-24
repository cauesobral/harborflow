from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.dominio.usuario import EventoDeAcesso, Perfil
from app.esquemas.comum import IdDoBanco

SENHA_MIN, SENHA_MAX = 8, 128

NomeDeUsuario = Annotated[str, Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9._-]+$")]
Senha = Annotated[SecretStr, Field(min_length=SENHA_MIN, max_length=SENHA_MAX)]


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CredenciaisEntrada(Entrada):
    # Sem as regras de cadastro, para que toda tentativa errada receba a mesma resposta
    nome_usuario: str = Field(min_length=1, max_length=128)
    senha: SecretStr = Field(min_length=1, max_length=SENHA_MAX)


class UsuarioEntrada(Entrada):
    nome_usuario: NomeDeUsuario
    senha: Senha
    perfil: Perfil = Perfil.OPERADOR
    porto_id: str | None = Field(None, description="Obrigatório para operadores")


class UsuarioAlteracao(Entrada):
    """Só os campos informados mudam."""

    senha: Senha | None = None
    perfil: Perfil | None = None
    porto_id: str | None = None
    ativo: bool | None = None


class UsuarioSaida(BaseModel):
    id: IdDoBanco = Field(validation_alias="_id")
    nome_usuario: str
    perfil: Perfil
    porto_id: str | None
    ativo: bool
    criado_em: datetime


class AcessoSaida(BaseModel):
    id: IdDoBanco = Field(validation_alias="_id")
    usuario_id: IdDoBanco | None
    nome_usuario: str | None = None
    evento: EventoDeAcesso
    ocorrido_em: datetime
    ip: str | None
    navegador: str | None
