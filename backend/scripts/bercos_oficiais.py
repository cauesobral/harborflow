"""Berços reais de Santos e Paranaguá, com o nome que cada porto usa nas listas de navios.

Fontes, consultadas em dezembro de 2026:

- Santos: tabela "Calados operacionais dos berços de atracação", no site da Autoridade Portuária.
  Vale o calado na baixa-mar. O comprimento de lá é o do berço, e não o do maior navio aceito (o
  TEG tem 168 m e recebe navios de 225 m), então o limite fica sem informação. Os terminais
  privados não estão na tabela: Cutrale, EPORT e Ultrafértil ficam também sem o calado.
- Paranaguá: calados da página "Calados" da Portos do Paraná e comprimentos da Portaria 014/2025,
  item 5.1.1. O limite de 368 m é o do cais comercial inteiro. Os calados que mudam conforme a
  hora ou o navio entram com o menor valor.

As cargas de cada berço são as que os próprios portos publicaram para ele nas listas, porque não há
uma tabela oficial com isso. O administrador pode corrigir tudo no cadastro.
"""

from typing import Any

from app.dominio.escala import TipoCarga

CONTEINERES = TipoCarga.CONTEINERES
SOLIDO = TipoCarga.GRANEL_SOLIDO
LIQUIDO = TipoCarga.GRANEL_LIQUIDO
GERAL = TipoCarga.CARGA_GERAL

CAIS_COMERCIAL_DE_PARANAGUA_M = 368.0


def _berco(
    nome: str, calado_m: float | None, *cargas: TipoCarga, comprimento_m: float | None = None
) -> dict[str, Any]:
    return {
        "nome_no_porto": nome,
        "identificador": nome,
        "comprimento_max_m": comprimento_m,
        "calado_max_m": calado_m,
        "tipos_carga": sorted(cargas),
        "em_manutencao": False,
    }


def _comercial(nome: str, calado_m: float, *cargas: TipoCarga) -> dict[str, Any]:
    return _berco(nome, calado_m, *cargas, comprimento_m=CAIS_COMERCIAL_DE_PARANAGUA_M)


BERCOS_OFICIAIS = {
    "santos": [
        _berco("Alamoa 1", 12.4, LIQUIDO),
        _berco("Alamoa 2", 12.4, LIQUIDO),
        _berco("Alamoa 3", 12.4, LIQUIDO),
        _berco("Alamoa 4", 11.4, LIQUIDO),
        _berco("BTP 1", 14.2, CONTEINERES),
        _berco("BTP 2", 14.2, CONTEINERES),
        _berco("BTP 3", 14.2, CONTEINERES),
        _berco("Ilha Barnabé Oeste", 12.8, LIQUIDO),
        _berco("AGEO 1", 11.9, LIQUIDO),
        _berco("Ilha Barnabé SP", 10.0, LIQUIDO),
        _berco("Ilha Barnabé BC", 10.0, LIQUIDO),
        _berco("Saboó 1", 10.4, GERAL, SOLIDO),
        _berco("Saboó 2", 10.4, GERAL, SOLIDO),
        _berco("Saboó 3", 10.4, GERAL, SOLIDO),
        _berco("Saboó 4", 11.9, GERAL, SOLIDO, CONTEINERES),
        _berco("Corte", 10.3, GERAL),
        _berco("Valongo", 13.4, CONTEINERES, GERAL),
        _berco("Armazém 12", 10.1, SOLIDO),  # 12,7 m só até 190 m de comprimento
        _berco("Armazém 12A", 14.2, SOLIDO),  # com as defensas que afastam o navio do cais
        _berco("Armazém 13/14", 13.8, SOLIDO),
        _berco("Armazém 15", 14.2, SOLIDO, GERAL),
        _berco("Armazém 16/17", 14.2, SOLIDO),
        _berco("Armazém 19", 14.2, SOLIDO),
        _berco("Armazém 20/21", 12.9, SOLIDO),
        _berco("Armazém 23", 14.0, SOLIDO),
        _berco("Curva 23", 7.2, GERAL),
        _berco("Armazém 25", 8.6, GERAL),
        _berco("Outeirinhos 1", 14.0, GERAL),
        _berco("Outeirinhos 2", 14.2, GERAL),
        _berco("Outeirinhos 3", 13.5, GERAL, SOLIDO),
        _berco("Armazém 29", 11.4, LIQUIDO, SOLIDO),
        _berco("Armazém 30", 11.4, SOLIDO, GERAL),
        _berco("Armazém 31", 11.4, SOLIDO, GERAL),
        _berco("Armazém 32", 11.4, SOLIDO, GERAL),
        _berco("Armazém 33", 11.4, SOLIDO, GERAL),
        _berco("Armazém 34", 11.4, SOLIDO, GERAL),
        _berco("Armazém 35.1", 13.2, SOLIDO, GERAL),
        _berco("Armazém 35.2", 13.2, SOLIDO, GERAL),
        _berco("Armazém 37.1", 13.4, SOLIDO, GERAL),
        _berco("Armazém 37.2", 13.4, SOLIDO, GERAL),
        _berco("Armazém 38", 13.5, SOLIDO),
        _berco("Armazém 39", 13.5, SOLIDO),
        _berco("TEAG", 12.8, SOLIDO),
        _berco("TEG", 13.0, SOLIDO),
        _berco("TERMAG", 13.9, SOLIDO),
        _berco("TGG", 13.4, SOLIDO),
        _berco("Tecon 1.1", 14.2, CONTEINERES),
        _berco("Tecon 1.2", 14.2, CONTEINERES),
        _berco("Tecon 2", 14.2, CONTEINERES),
        _berco("Tecon 3", 14.2, CONTEINERES),
        _berco("TEV", 14.2, GERAL),
        _berco("Cutrale", None, LIQUIDO, SOLIDO),
        _berco("EPORT 1", None, CONTEINERES, GERAL, SOLIDO),
        _berco("EPORT 2", None, CONTEINERES, GERAL, SOLIDO),
        _berco("EPORT 3", None, CONTEINERES, GERAL, SOLIDO),
        _berco("EPORT 4", None, CONTEINERES, GERAL, SOLIDO),
        _berco("Ultrafértil 1", None, SOLIDO, LIQUIDO),
        _berco("Ultrafértil 2", None, SOLIDO, LIQUIDO),
        _berco("Ultrafértil 3", None, SOLIDO, LIQUIDO),
        _berco("Ultrafértil 4", None, SOLIDO, LIQUIDO),
    ],
    "paranagua": [
        _berco("113", 7.9, SOLIDO, comprimento_m=200.0),
        _berco("114", 7.9, SOLIDO, comprimento_m=200.0),
        _berco("141", 11.6, LIQUIDO, comprimento_m=190.0),
        _berco("142", 11.6, LIQUIDO, comprimento_m=190.0),
        _berco("143", 13.3, LIQUIDO, comprimento_m=235.0),
        _berco("144", 13.0, LIQUIDO, comprimento_m=190.0),
        _berco("200", 13.1, SOLIDO, comprimento_m=290.0),
        _berco("200A", 10.5, SOLIDO, comprimento_m=200.0),
        _comercial("201", 13.3, SOLIDO),
        _comercial("202", 13.3, SOLIDO, GERAL),
        _comercial("204", 13.3, SOLIDO),
        _comercial("205", 12.0, SOLIDO),
        _comercial("206", 11.0, SOLIDO),
        _comercial("208", 12.5, SOLIDO),
        _comercial("209", 13.3, SOLIDO),
        _comercial("211", 13.3, SOLIDO),
        _comercial("212", 13.3, SOLIDO),
        _comercial("213", 13.3, SOLIDO),
        _comercial("214", 13.1, SOLIDO),
        _comercial("215", 12.3, CONTEINERES, GERAL),
        _comercial("216", 13.3, CONTEINERES),
        _comercial("218", 13.3, CONTEINERES),
        _berco("219", 9.5, GERAL, CONTEINERES, comprimento_m=200.0),
    ],
}
