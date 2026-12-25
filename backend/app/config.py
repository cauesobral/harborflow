from typing import Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# O segredo do .env.example e do compose.yaml, que qualquer um pode ler no repositório
SEGREDO_DE_DESENVOLVIMENTO = "valor-publico-apenas-para-desenvolvimento-local"


class Config(BaseSettings):
    """Configuração lida das variáveis de ambiente e, em desenvolvimento, do .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    mongodb_uri: SecretStr = Field(validation_alias="MONGODB_URI")
    mongodb_banco: str = Field("harborflow", validation_alias="MONGODB_BANCO")
    mongodb_timeout_ms: int = Field(3000, gt=0, validation_alias="MONGODB_TIMEOUT_MS")
    # Assina as sessões. Trocar o valor desconecta todos os usuários.
    jwt_segredo: SecretStr = Field(min_length=32, validation_alias="JWT_SEGREDO")

    # Opcionais. Sem o reCAPTCHA, o login não pede a verificação e o cadastro fica desligado.
    # Sem o SMTP, a recuperação de senha fica desligada.
    recaptcha_chave_do_site: str | None = Field(None, validation_alias="RECAPTCHA_CHAVE_DO_SITE")
    recaptcha_chave_secreta: SecretStr | None = Field(
        None, validation_alias="RECAPTCHA_CHAVE_SECRETA"
    )
    # Sem o ID do cliente, o botão "Continuar com o Google" não aparece. Ele é público
    google_cliente_id: str | None = Field(None, validation_alias="GOOGLE_CLIENTE_ID")
    smtp_servidor: str | None = Field(None, validation_alias="SMTP_SERVIDOR")
    smtp_porta: int = Field(465, gt=0, validation_alias="SMTP_PORTA")
    # Com usuário, a conexão usa TLS e login. Sem ele, só serve para o Mailpit local.
    smtp_usuario: str | None = Field(None, validation_alias="SMTP_USUARIO")
    smtp_senha: SecretStr | None = Field(None, validation_alias="SMTP_SENHA")
    smtp_remetente: str | None = Field(None, validation_alias="SMTP_REMETENTE")
    # Sem o RabbitMQ, os relatórios ficam desligados
    rabbitmq_url: SecretStr | None = Field(None, validation_alias="RABBITMQ_URL")
    # Senha de quem coleta as métricas. Sem ela, a rota de métricas não existe
    metricas_token: SecretStr | None = Field(None, validation_alias="METRICAS_TOKEN")
    # A própria Vercel define VERCEL=1. Lá, quem consome a fila é a API
    na_vercel: bool = Field(False, validation_alias="VERCEL")
    # Endereço usado nos links dos e-mails. Não vem do cabeçalho Host, que o cliente escolhe.
    site_url: str = Field("http://localhost:5173", validation_alias="SITE_URL")

    @model_validator(mode="after")
    def _recusar_segredo_publico(self) -> Self:
        """Com ele, qualquer pessoa assinaria uma sessão de administrador."""
        if self.na_vercel and self.jwt_segredo.get_secret_value() == SEGREDO_DE_DESENVOLVIMENTO:
            raise ValueError("JWT_SEGREDO é o valor público de desenvolvimento: gere outro")
        return self
