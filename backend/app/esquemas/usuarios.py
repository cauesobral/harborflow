from datetime import datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    Base64Bytes,
    BaseModel,
    BeforeValidator,
    EmailStr,
    Field,
    SecretStr,
    field_validator,
)

from app.dominio.usuario import EventoDeAcesso, Perfil, normalizar_email
from app.esquemas.comum import Entrada, IdDoBanco

SENHA_MIN, SENHA_MAX = 8, 128
FOTO_MAX_BASE64 = 140_000  # cerca de 100 KB; o site envia por volta de 20 KB

NomeDeUsuario = Annotated[str, Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9._-]+$")]
Senha = Annotated[SecretStr, Field(min_length=SENHA_MIN, max_length=SENHA_MAX)]
Email = Annotated[EmailStr, AfterValidator(normalizar_email)]
RespostaDoRecaptcha = Annotated[
    str | None, Field(max_length=8192, description="Código gerado pelo reCAPTCHA no navegador")
]


class CredenciaisEntrada(Entrada):
    # Sem as regras de cadastro, para que toda tentativa errada receba a mesma resposta
    nome_usuario: str = Field(min_length=1, max_length=128)
    senha: SecretStr = Field(min_length=1, max_length=SENHA_MAX)
    recaptcha: RespostaDoRecaptcha = None


class GoogleEntrada(Entrada):
    credencial: SecretStr = Field(
        min_length=1, max_length=8192, description="Token de identidade entregue pelo Google"
    )
    senha: SecretStr | None = Field(
        None,
        min_length=1,
        max_length=SENHA_MAX,
        description="Só para ligar ao Google uma conta que já existe com o mesmo e-mail",
    )


class OpcoesDeAcesso(BaseModel):
    """O que a tela de login pode oferecer, conforme a configuração da API."""

    recaptcha_chave: str | None = Field(description="Chave pública; nula se não for exigido")
    google_cliente_id: str | None = Field(description="ID público; nulo se desligado")
    cadastro: bool
    recuperacao: bool


class CadastroEntrada(Entrada):
    email: Email
    recaptcha: RespostaDoRecaptcha = None


class ConfirmacaoEntrada(Entrada):
    """O nome e a senha vêm só aqui, de quem abriu o link: quem pediu o cadastro com o e-mail
    de outra pessoa não pode deixar uma senha escolhida para ela."""

    token: SecretStr = Field(min_length=1, max_length=128)
    nome_usuario: NomeDeUsuario
    senha: Senha


class RecuperacaoEntrada(Entrada):
    email: Email
    recaptcha: RespostaDoRecaptcha = None


class LinkDaSenhaEntrada(Entrada):
    token: SecretStr = Field(min_length=1, max_length=128)


class NovaSenhaEntrada(LinkDaSenhaEntrada):
    senha: Senha


class ContaAlteracao(Entrada):
    nome_usuario: NomeDeUsuario


class TrocaDeEmailEntrada(Entrada):
    email: Email
    senha_atual: SecretStr = Field(min_length=1, max_length=SENHA_MAX)


class ConfirmacaoDaTrocaEntrada(Entrada):
    token: SecretStr = Field(min_length=1, max_length=128)


class TrocaDeSenhaEntrada(Entrada):
    senha_atual: SecretStr = Field(min_length=1, max_length=SENHA_MAX)
    senha_nova: Senha


class FotoEntrada(Entrada):
    imagem: Annotated[Base64Bytes, Field(description="JPEG em base64")]

    @field_validator("imagem", mode="before")
    @classmethod
    def _limitar(cls, valor: object) -> object:
        # Antes de decodificar, porque o limite do campo valeria só depois
        if isinstance(valor, str) and len(valor) > FOTO_MAX_BASE64:
            raise ValueError("A foto é grande demais.")
        return valor


class ExclusaoEntrada(Entrada):
    confirmacao: SecretStr = Field(
        min_length=1,
        max_length=SENHA_MAX,
        description="A senha ou, se a conta não tiver uma, o nome de usuário",
    )


class UsuarioEntrada(Entrada):
    nome_usuario: NomeDeUsuario
    email: Email | None = Field(None, description="Necessário para recuperar a senha")
    senha: Senha
    perfil: Perfil = Perfil.OPERADOR
    porto_id: str | None = Field(None, description="Obrigatório para operadores")


class UsuarioAlteracao(Entrada):
    """Só os campos informados mudam."""

    email: Email | None = None
    senha: Senha | None = None
    perfil: Perfil | None = None
    porto_id: str | None = None
    ativo: bool | None = None


class UsuarioSaida(BaseModel):
    id: IdDoBanco = Field(validation_alias="_id")
    nome_usuario: str
    email: str | None = None
    perfil: Perfil
    porto_id: str | None
    ativo: bool
    criado_em: datetime


class ContaSaida(UsuarioSaida):
    """A conta de quem está conectado, com o que só interessa à própria pessoa."""

    # Só diz se existe: o hash nunca sai da API
    tem_senha: Annotated[bool, BeforeValidator(bool), Field(validation_alias="senha_hash")]
    foto_em: datetime | None = Field(None, description="Quando a foto mudou; nulo se não houver")


class AcessoSaida(BaseModel):
    id: IdDoBanco = Field(validation_alias="_id")
    usuario_id: IdDoBanco | None
    nome_usuario: str | None = None
    evento: EventoDeAcesso
    ocorrido_em: datetime
    ip: str | None
    navegador: str | None
