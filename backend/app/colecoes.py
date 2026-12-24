"""Coleções do MongoDB: validação e índices.

Faz o papel que o Flyway ou o Alembic teriam em um banco relacional. `preparar_banco` pode
rodar quantas vezes for preciso: cria o que falta e atualiza as regras de validação.
"""

from typing import Any

from pymongo import ASCENDING, DESCENDING, IndexModel
from pymongo.database import Database

from app.banco import Documento
from app.dominio.escala import SituacaoDaEscala, TipoCarga
from app.dominio.politicas import NomeDaPolitica
from app.dominio.usuario import PERFIS_DE_CONSULTA, EventoDeAcesso, Perfil

RETENCAO_DE_ACESSOS_S = 90 * 24 * 60 * 60
VALIDADE_DA_RECUPERACAO_S = 60 * 60

TEXTO = {"bsonType": "string", "minLength": 1}
NUMERO = {"bsonType": "number"}
POSITIVO = {"bsonType": "number", "minimum": 0, "exclusiveMinimum": True}
NAO_NEGATIVO = {"bsonType": "number", "minimum": 0}
DATA = {"bsonType": "date"}
ID = {"bsonType": "objectId"}
BOOLEANO = {"bsonType": "bool"}
TIPO_CARGA = {"enum": list(TipoCarga)}
POLITICA = {"enum": list(NomeDaPolitica)}


def objeto(campos: dict[str, Any], *, opcionais: tuple[str, ...] = ()) -> dict[str, Any]:
    return {
        "bsonType": "object",
        "required": [campo for campo in campos if campo not in opcionais],
        "properties": campos,
    }


def ou_nulo(regra: dict[str, Any]) -> dict[str, Any]:
    return {"anyOf": [{"bsonType": "null"}, regra]}


PORTO = objeto(
    {
        "_id": TEXTO,
        "nome": TEXTO,
        "latitude": {"bsonType": "number", "minimum": -90, "maximum": 90},
        "longitude": {"bsonType": "number", "minimum": -180, "maximum": 180},
        "profundidade_canal_m": POSITIVO,
        "nivel_medio_m": NUMERO,
        "limites": objeto(
            {
                "vento_critico_ms": POSITIVO,
                "chuva_critica_mm": POSITIVO,
                "mare_minima_m": NUMERO,
            }
        ),
        "politica_padrao": POLITICA,
    }
)

BERCO = objeto(
    {
        "porto_id": TEXTO,
        "identificador": TEXTO,
        "comprimento_max_m": POSITIVO,
        "tipos_carga": {
            "bsonType": "array",
            "minItems": 1,
            "uniqueItems": True,
            "items": TIPO_CARGA,
        },
        "em_manutencao": BOOLEANO,
    }
)

ATRACACAO = objeto(
    {
        "berco_id": ID,
        "berco_identificador": TEXTO,
        "inicio": DATA,
        "fim": ou_nulo(DATA),
        "operador_id": ID,
        "politica": ou_nulo(POLITICA),
    }
)

ESCALA = objeto(
    {
        "porto_id": TEXTO,
        "navio": objeto({"nome": TEXTO, "comprimento_m": POSITIVO, "capacidade": POSITIVO}),
        "calado_m": POSITIVO,
        "carga": objeto(
            {
                "tipo": TIPO_CARGA,
                "volume": POSITIVO,
                "origem": {"bsonType": "string"},
                "destino": {"bsonType": "string"},
            }
        ),
        "chegou_em": DATA,
        "situacao": {"enum": list(SituacaoDaEscala)},
        "atracacao": ATRACACAO,
    },
    opcionais=("atracacao",),
) | {
    # A situação e a atracação precisam contar a mesma história
    "oneOf": [
        {
            "properties": {
                "situacao": {"enum": [SituacaoDaEscala.NA_FILA, SituacaoDaEscala.CANCELADA]}
            },
            "not": {"required": ["atracacao"]},
        },
        {
            "properties": {
                "situacao": {"enum": [SituacaoDaEscala.ATRACADA]},
                "atracacao": {"properties": {"fim": {"bsonType": "null"}}},
            },
            "required": ["atracacao"],
        },
        {
            "properties": {
                "situacao": {"enum": [SituacaoDaEscala.CONCLUIDA]},
                "atracacao": {"properties": {"fim": DATA}},
            },
            "required": ["atracacao"],
        },
    ]
}

USUARIO = objeto(
    {
        "nome_usuario": TEXTO,
        "email": ou_nulo(TEXTO),
        "senha_hash": TEXTO,
        "senha_definida_em": DATA,
        "perfil": {"enum": list(Perfil)},
        "porto_id": ou_nulo(TEXTO),
        "ativo": BOOLEANO,
        "criado_em": DATA,
    },
    opcionais=("email",),  # as contas anteriores ao cadastro pelo site não têm
) | {
    "anyOf": [
        {"properties": {"perfil": {"enum": [Perfil.ADMINISTRADOR, *PERFIS_DE_CONSULTA]}}},
        {"properties": {"porto_id": TEXTO}},
    ]
}

ACESSO = objeto(
    {
        "usuario_id": ou_nulo(ID),
        "conta": ou_nulo(TEXTO),
        "evento": {"enum": list(EventoDeAcesso)},
        "ocorrido_em": DATA,
        "ip": ou_nulo(TEXTO),
        "navegador": ou_nulo(TEXTO),
    }
)

RECUPERACAO = objeto({"usuario_id": ID, "email": TEXTO, "token_hash": TEXTO, "criada_em": DATA})

PREVISAO = objeto(
    {
        "porto_id": TEXTO,
        "hora": DATA,
        "clima": ou_nulo(
            objeto({"vento_ms": NAO_NEGATIVO, "chuva_mm": NAO_NEGATIVO, "obtido_em": DATA})
        ),
        "mare": ou_nulo(objeto({"altura_m": NUMERO, "obtido_em": DATA})),
    }
)

COLECOES: dict[str, tuple[dict[str, Any], list[IndexModel]]] = {
    "portos": (PORTO, []),
    "bercos": (
        BERCO,
        [
            IndexModel(
                [("porto_id", ASCENDING), ("identificador", ASCENDING)],
                name="berco_unico_no_porto",
                unique=True,
            )
        ],
    ),
    "escalas": (
        ESCALA,
        [
            # Garante um navio por berço: só as escalas atracadas entram no índice
            IndexModel(
                "atracacao.berco_id",
                name="um_navio_por_berco",
                unique=True,
                partialFilterExpression={"situacao": SituacaoDaEscala.ATRACADA},
            ),
            IndexModel(
                [("porto_id", ASCENDING), ("situacao", ASCENDING), ("chegou_em", ASCENDING)],
                name="fila_do_porto",
            ),
            IndexModel(
                [("porto_id", ASCENDING), ("atracacao.inicio", DESCENDING)],
                name="historico_do_porto",
            ),
        ],
    ),
    "usuarios": (
        USUARIO,
        [
            IndexModel("nome_usuario", name="nome_unico", unique=True),
            IndexModel(
                "email",
                name="email_unico",
                unique=True,
                # Várias contas podem não ter e-mail
                partialFilterExpression={"email": {"$type": "string"}},
            ),
        ],
    ),
    "acessos": (
        ACESSO,
        [
            IndexModel("ocorrido_em", name="expiracao", expireAfterSeconds=RETENCAO_DE_ACESSOS_S),
            IndexModel(
                [("usuario_id", ASCENDING), ("ocorrido_em", DESCENDING)],
                name="acessos_do_usuario",
            ),
            IndexModel(
                [("conta", ASCENDING), ("ip", ASCENDING), ("ocorrido_em", DESCENDING)],
                name="tentativas_da_conta",
            ),
        ],
    ),
    "recuperacoes": (
        RECUPERACAO,
        [
            IndexModel("criada_em", name="expiracao", expireAfterSeconds=VALIDADE_DA_RECUPERACAO_S),
            IndexModel("token_hash", name="token_unico", unique=True),
            IndexModel("usuario_id", name="pedidos_do_usuario"),
        ],
    ),
    "previsoes": (
        PREVISAO,
        [
            IndexModel(
                [("porto_id", ASCENDING), ("hora", ASCENDING)],
                name="previsao_unica_por_hora",
                unique=True,
            )
        ],
    ),
}


def preparar_banco(banco: Database[Documento]) -> None:
    existentes = set(banco.list_collection_names())
    for nome, (esquema, indices) in COLECOES.items():
        validador = {"$jsonSchema": esquema}
        if nome in existentes:
            banco.command("collMod", nome, validator=validador)
        else:
            banco.create_collection(nome, validator=validador)
        if indices:
            banco[nome].create_indexes(indices)
