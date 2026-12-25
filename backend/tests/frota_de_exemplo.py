"""Os navios do app desktop, inventados, para os testes que precisam de uma fila."""

import json
from datetime import datetime, timedelta
from pathlib import Path

from pymongo.database import Database

from app.banco import Documento
from app.dominio.escala import SituacaoDaEscala
from scripts.importar_json import ARQUIVOS, TIPOS_CARGA


def incluir_frota(banco: Database[Documento], pasta: Path, agora: datetime) -> None:
    """Inclui as escalas como as versões anteriores as importavam, um navio por hora."""
    for porto_id, arquivo in ARQUIVOS.items():
        navios = json.loads((pasta / arquivo).read_text(encoding="utf-8"))["navios"]
        banco["escalas"].insert_many(
            [
                {
                    "porto_id": porto_id,
                    "navio": {
                        "nome": navio["nome"],
                        "comprimento_m": navio["tamanho"],
                        "capacidade": navio["capacidade"],
                    },
                    "calado_m": navio["calado"],
                    "carga": {
                        "tipo": TIPOS_CARGA[navio["carga_tipo"]],
                        "volume": navio["carga_volume"],
                        "origem": navio["carga_origem"],
                        "destino": navio["carga_destino"],
                    },
                    "chegou_em": agora - timedelta(hours=len(navios) - posicao),
                    "situacao": SituacaoDaEscala.NA_FILA,
                }
                for posicao, navio in enumerate(navios)
            ]
        )
