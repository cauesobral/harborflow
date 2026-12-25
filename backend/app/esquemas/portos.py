"""Portos e as configurações de cada um."""

from pydantic import BaseModel, Field

from app.dominio.politicas import NomeDaPolitica
from app.esquemas.comum import EntradaDeCadastro, Positivo


class Limites(EntradaDeCadastro):
    vento_critico_ms: Positivo = Field(description="A partir dele, nenhum navio atraca")
    chuva_critica_mm: Positivo = Field(
        description="Por hora. A partir dela, a operação de granel sólido para"
    )
    mare_minima_m: float = Field(allow_inf_nan=False)


class ConfiguracaoEntrada(EntradaDeCadastro):
    """Só os campos informados mudam. `limites` é substituído por inteiro."""

    limites: Limites | None = None
    politica_padrao: NomeDaPolitica | None = None


class PortoSaida(BaseModel):
    id: str = Field(validation_alias="_id")
    nome: str
    latitude: float
    longitude: float
    profundidade_canal_m: float
    limites: Limites
    politica_padrao: NomeDaPolitica
