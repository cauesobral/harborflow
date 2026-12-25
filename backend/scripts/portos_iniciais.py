"""Cadastro inicial dos portos. Só entram os que publicam a lista oficial de navios esperados.

Coordenadas e nível médio vêm das Tábuas de Marés da Marinha do Brasil. O nível médio é a altura
do nível médio do mar acima do nível de redução, a referência das profundidades. A Open-Meteo
informa a maré a partir do nível médio, então os dois precisam ser somados.

A profundidade é a do trecho mais raso do acesso ao porto. Valores consultados em dezembro de
2026. São uma simplificação para demonstração e não servem para navegação.
"""

from typing import Any

from app.dominio.politicas import NomeDaPolitica

# As normas mandam parar o granel sólido com qualquer chuva; abaixo disto é só garoa
CHUVA_QUE_PARA_A_OPERACAO_MM = 0.5
MARE_MINIMA_M = 1.0


def _porto(
    porto_id: str,
    nome: str,
    *,
    latitude: float,
    longitude: float,
    profundidade_canal_m: float,
    nivel_medio_m: float,
    vento_critico_ms: float,
) -> dict[str, Any]:
    return {
        "_id": porto_id,
        "nome": nome,
        "latitude": latitude,
        "longitude": longitude,
        "profundidade_canal_m": profundidade_canal_m,
        "nivel_medio_m": nivel_medio_m,
        "limites": {
            "vento_critico_ms": vento_critico_ms,
            "chuva_critica_mm": CHUVA_QUE_PARA_A_OPERACAO_MM,
            "mare_minima_m": MARE_MINIMA_M,
        },
        "politica_padrao": NomeDaPolitica.TIPO_DE_ATRACACAO,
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
        vento_critico_ms=15.4,  # 30 nós, a condição vermelha da NPCP de São Paulo
    ),
    # Portaria 114/2026 da Portos do Paraná, anexo 2, item 5.2.1
    _porto(
        "paranagua",
        "Porto de Paranaguá",
        latitude=-25.5017,
        longitude=-48.5317,
        profundidade_canal_m=14.5,
        nivel_medio_m=0.99,
        vento_critico_ms=10.8,  # 21 nós
    ),
]
