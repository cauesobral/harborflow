"""Criação dos documentos embutidos na escala: a atracação e os registros do diário.

O operador e a importação passam por aqui, para que os dois gravem sempre os mesmos campos.
"""

from datetime import datetime

from bson import ObjectId

from app.banco import Documento
from app.dominio.escala import TipoCarga
from app.dominio.movimentacao import Evento
from app.dominio.politicas import NomeDaPolitica


def nova_atracacao(
    berco: Documento,
    carga: TipoCarga | None,
    inicio: datetime | None,
    *,
    operador_id: ObjectId | None = None,
    politica: NomeDaPolitica | None = None,
    praticos: int | None = None,
    rebocadores: int | None = None,
) -> Documento:
    """A entrada do navio no berço. Sem `operador_id`, foi o porto que a informou."""
    return {
        "berco_id": berco["_id"],
        "berco_identificador": berco["identificador"],
        "inicio": inicio,
        "operacao_inicio": None,
        "operacao_fim": None,
        "fim": None,
        "operador_id": operador_id,
        "politica": politica,
        "paradas": [],
        # Copiada para que uma mudança no cadastro não altere o histórico
        "prancha_minima": berco.get("pranchas_minimas", {}).get(carga),
        "praticos": praticos,
        "rebocadores": rebocadores,
    }


def novo_registro(
    evento: Evento,
    ocorrido_em: datetime,
    agora: datetime,
    *,
    usuario_id: ObjectId | None = None,
    corrige: datetime | None = None,
    motivo: str | None = None,
) -> Documento:
    """Um item do diário. Sem `usuario_id`, foi o porto que o informou."""
    return {
        "evento": evento,
        "ocorrido_em": ocorrido_em,
        "registrado_em": agora,
        "usuario_id": usuario_id,
        "corrige": corrige,
        "motivo": motivo,
    }
