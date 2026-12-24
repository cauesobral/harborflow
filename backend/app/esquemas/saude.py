from typing import Literal

from pydantic import BaseModel


class SaudeSaida(BaseModel):
    api: Literal["ok"] = "ok"
    banco: Literal["ok", "indisponivel"]
