"""Previsão horária da Open-Meteo, gratuita para uso não comercial e sem chave."""

from datetime import UTC, datetime
from typing import Any

import httpx2

URL_CLIMA = "https://api.open-meteo.com/v1/forecast"
URL_MARE = "https://marine-api.open-meteo.com/v1/marine"
HORAS = 24
TIMEOUT_S = 5.0


class PrevisaoIndisponivel(Exception):
    pass


def criar_cliente_http() -> httpx2.Client:
    return httpx2.Client(timeout=TIMEOUT_S)


class OpenMeteo:
    """Cada consulta devolve os dados por hora, em UTC. Horas sem dado ficam de fora."""

    def __init__(self, http: httpx2.Client) -> None:
        self._http = http

    def clima(self, latitude: float, longitude: float) -> dict[datetime, dict[str, float]]:
        campos = {"vento_ms": "wind_speed_10m", "chuva_mm": "precipitation"}
        return self._consultar(URL_CLIMA, latitude, longitude, campos, wind_speed_unit="ms")

    def mare(self, latitude: float, longitude: float) -> dict[datetime, dict[str, float]]:
        campos = {"altura_m": "sea_level_height_msl"}
        return self._consultar(URL_MARE, latitude, longitude, campos)

    def _consultar(
        self,
        url: str,
        latitude: float,
        longitude: float,
        campos: dict[str, str],
        **extras: str,
    ) -> dict[datetime, dict[str, float]]:
        parametros: dict[str, Any] = {
            "latitude": latitude,
            "longitude": longitude,
            "hourly": ",".join(campos.values()),
            "forecast_hours": HORAS,
            "timezone": "GMT",
            "timeformat": "unixtime",
            **extras,
        }
        try:
            resposta = self._http.get(url, params=parametros)
            resposta.raise_for_status()
            series = resposta.json()["hourly"]
            linhas = zip(*(series[c] for c in ("time", *campos.values())), strict=True)
            return {
                datetime.fromtimestamp(hora, UTC): {
                    campo: float(valor) for campo, valor in zip(campos, valores, strict=True)
                }
                for hora, *valores in linhas
                if None not in valores
            }
        except httpx2.HTTPStatusError as erro:
            raise PrevisaoIndisponivel(f"HTTP {erro.response.status_code}") from erro
        except (httpx2.HTTPError, KeyError, TypeError, ValueError) as erro:
            raise PrevisaoIndisponivel(type(erro).__name__) from erro
