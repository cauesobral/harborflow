from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    """Configuração lida das variáveis de ambiente e, em desenvolvimento, do .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    mongodb_uri: SecretStr = Field(validation_alias="MONGODB_URI")
    mongodb_banco: str = Field("harborflow", validation_alias="MONGODB_BANCO")
    mongodb_timeout_ms: int = Field(3000, gt=0, validation_alias="MONGODB_TIMEOUT_MS")
    # Assina as sessões. Trocar o valor desconecta todos os usuários.
    jwt_segredo: SecretStr = Field(min_length=32, validation_alias="JWT_SEGREDO")
