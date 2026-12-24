"""Cadastro inicial dos quatro portos.

Coordenadas e nível médio vêm das Tábuas de Marés da Marinha do Brasil. O nível médio é a altura
do nível médio do mar acima do nível de redução, a referência das profundidades. A Open-Meteo
informa a maré a partir do nível médio, então os dois precisam ser somados.

A profundidade é a do trecho mais raso do acesso ao porto. Valores consultados em dezembro de
2026. São uma simplificação para demonstração e não servem para navegação.
"""

from typing import Any

from app.dominio.politicas import NomeDaPolitica

# Padrões do app desktop: 60 km/h de vento, 50 mm/h de chuva e 1 m de maré
LIMITES_PADRAO = {"vento_critico_ms": 16.7, "chuva_critica_mm": 50.0, "mare_minima_m": 1.0}


def _porto(
    porto_id: str,
    nome: str,
    *,
    latitude: float,
    longitude: float,
    profundidade_canal_m: float,
    nivel_medio_m: float,
) -> dict[str, Any]:
    return {
        "_id": porto_id,
        "nome": nome,
        "latitude": latitude,
        "longitude": longitude,
        "profundidade_canal_m": profundidade_canal_m,
        "nivel_medio_m": nivel_medio_m,
        "limites": dict(LIMITES_PADRAO),
        "politica_padrao": NomeDaPolitica.ORDEM_DE_CHEGADA,
    }


PORTOS_INICIAIS = [
    # https://agenciainfra.com/blog/aps-inicia-projeto-para-aprofundar-canal-do-porto-de-santos/
    _porto(
        "santos",
        "Porto de Santos",
        latitude=-23.9567,
        longitude=-46.3083,
        profundidade_canal_m=15.0,
        nivel_medio_m=0.78,
    ),
    # https://agenciainfra.com/blog/porto-do-rio-de-janeiro-passa-a-receber-navios-de-ate-366-metros/
    _porto(
        "rio",
        "Porto do Rio de Janeiro",
        latitude=-22.8967,
        longitude=-43.1660,
        profundidade_canal_m=16.2,
        nivel_medio_m=0.69,
    ),
    # Portaria 114/2026 da Portos do Paraná, anexo 2, item 5.2.1
    _porto(
        "paranagua",
        "Porto de Paranaguá",
        latitude=-25.5017,
        longitude=-48.5317,
        profundidade_canal_m=14.5,
        nivel_medio_m=0.99,
    ),
    # https://agenciainfra.com/blog/marinha-homologa-novas-profundidades-no-porto-de-suape/
    _porto(
        "suape",
        "Porto de Suape",
        latitude=-8.3933,
        longitude=-34.9600,
        profundidade_canal_m=16.25,
        nivel_medio_m=1.27,
    ),
]
