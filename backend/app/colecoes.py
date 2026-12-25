"""Coleções do MongoDB: validação e índices.

Faz o papel que o Flyway ou o Alembic teriam em um banco relacional. `preparar_banco` pode
rodar quantas vezes for preciso: cria o que falta e atualiza as regras de validação.
"""

from typing import Any

from pymongo import ASCENDING, DESCENDING, IndexModel
from pymongo.database import Database

from app.banco import Documento
from app.dominio.escala import Anuente, SituacaoDaEscala, TipoCarga, TipoDeAtracacao
from app.dominio.movimentacao import Evento
from app.dominio.operacao import MotivoDaParada
from app.dominio.politicas import NomeDaPolitica
from app.dominio.relatorio import SituacaoDoRelatorio
from app.dominio.usuario import PERFIS_DE_CONSULTA, EventoDeAcesso, Perfil

RETENCAO_DE_ACESSOS_S = 90 * 24 * 60 * 60
VALIDADE_DA_RECUPERACAO_S = 60 * 60
VALIDADE_DO_CADASTRO_S = 24 * 60 * 60
RETENCAO_DE_RELATORIOS_S = 7 * 24 * 60 * 60

TEXTO = {"bsonType": "string", "minLength": 1}
NUMERO = {"bsonType": "number"}
POSITIVO = {"bsonType": "number", "minimum": 0, "exclusiveMinimum": True}
NAO_NEGATIVO = {"bsonType": "number", "minimum": 0}
DATA = {"bsonType": "date"}
DIA = {"bsonType": "string", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"}
ID = {"bsonType": "objectId"}
BOOLEANO = {"bsonType": "bool"}
TIPO_CARGA = {"enum": list(TipoCarga)}
POLITICA = {"enum": list(NomeDaPolitica)}


def objeto(campos: dict[str, Any], *, opcionais: tuple[str, ...] = ()) -> dict[str, Any]:
    regra: dict[str, Any] = {"bsonType": "object", "properties": campos}
    # O MongoDB não aceita uma lista vazia em `required`
    if obrigatorios := [campo for campo in campos if campo not in opcionais]:
        regra["required"] = obrigatorios
    return regra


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
        "comprimento_max_m": ou_nulo(POSITIVO),
        "tipos_carga": {
            "bsonType": "array",
            "minItems": 1,
            "uniqueItems": True,
            "items": TIPO_CARGA,
        },
        "calado_max_m": ou_nulo(POSITIVO),
        # Volume mínimo por dia, em cada carga
        "pranchas_minimas": {
            "bsonType": "object",
            "properties": {tipo.value: POSITIVO for tipo in TipoCarga},
            "additionalProperties": False,
        },
        "em_manutencao": BOOLEANO,
        # Navio sem carga a operar, como o de passageiros, que o porto mostra no berço
        "ocupado_por": ou_nulo(TEXTO),
        # Como a lista do porto o chama, mesmo que o administrador mude o identificador
        "nome_no_porto": TEXTO,
    },
    opcionais=(
        "comprimento_max_m",
        "calado_max_m",
        "pranchas_minimas",
        "ocupado_por",
        "nome_no_porto",
    ),
)

PARADA = objeto({"motivo": {"enum": list(MotivoDaParada)}, "inicio": DATA, "fim": ou_nulo(DATA)})
QUANTIDADE = {"bsonType": "int", "minimum": 0}

# Nulos no que veio do porto: nem todos os horários são publicados, e ninguém os registrou aqui
ATRACACAO = objeto(
    {
        "berco_id": ou_nulo(ID),
        "berco_identificador": ou_nulo(TEXTO),
        "inicio": ou_nulo(DATA),
        "operacao_inicio": ou_nulo(DATA),
        "operacao_fim": ou_nulo(DATA),
        "fim": ou_nulo(DATA),
        "operador_id": ou_nulo(ID),
        "politica": ou_nulo(POLITICA),
        "paradas": {"bsonType": "array", "items": PARADA},
        "prancha_minima": ou_nulo(POSITIVO),
        "praticos": ou_nulo(QUANTIDADE),
        "rebocadores": ou_nulo(QUANTIDADE),
    },
    # As atracações mais antigas não têm
    opcionais=(
        "operacao_inicio",
        "operacao_fim",
        "paradas",
        "prancha_minima",
        "praticos",
        "rebocadores",
    ),
)

# Diário da escala: só cresce. Uma correção é um registro novo, com o horário que substituiu
REGISTRO = objeto(
    {
        "evento": {"enum": list(Evento)},
        "ocorrido_em": DATA,
        "registrado_em": DATA,
        "usuario_id": ou_nulo(ID),  # nulo no que o porto informou
        "corrige": ou_nulo(DATA),
        "motivo": ou_nulo(TEXTO),
    }
)

# O que o porto informou por último; o que for diferente disso na escala, o operador alterou
IMPORTACAO = objeto(
    {
        "chaves": {"bsonType": "array", "minItems": 1, "items": TEXTO},
        "recebido": objeto(
            {
                "situacao": {"enum": list(SituacaoDaEscala)},
                "berco": TEXTO,
                "chegada_prevista": DATA,
                "chegou_em": DATA,
                "atracou_em": DATA,
                "calado_m": POSITIVO,
                "carga": objeto({"tipo": TIPO_CARGA, "volume": POSITIVO}),
            },
            opcionais=(
                "situacao",
                "berco",
                "chegada_prevista",
                "chegou_em",
                "atracou_em",
                "calado_m",
                "carga",
            ),
        ),
        "mercadorias": TEXTO,
        "visto_desde": DATA,
        "visto_em": DATA,
        # Veio de `scripts.importar_historico`, e não da lista do porto
        "historico": BOOLEANO,
    },
    opcionais=("mercadorias", "visto_desde", "visto_em", "historico"),
)

# Só o histórico dos dados abertos pode ficar sem a carga e o berço
COMPLETA_OU_HISTORICO = [
    {
        "properties": {
            "carga": {"properties": {"tipo": TIPO_CARGA, "volume": POSITIVO}},
            "atracacao": {"properties": {"berco_id": ID, "berco_identificador": TEXTO}},
        }
    },
    {
        "properties": {
            "situacao": {"enum": [SituacaoDaEscala.CONCLUIDA]},
            "importacao": {
                "properties": {"historico": {"enum": [True]}},
                "required": ["historico"],
            },
        },
        "required": ["importacao"],
    },
]

# Só o que veio do porto pode ficar sem um horário
CHEGADA_OU_IMPORTACAO = [{"required": ["chegou_em"]}, {"required": ["importacao"]}]
SAIDA_OU_IMPORTACAO = [
    {"properties": {"atracacao": {"properties": {"fim": DATA}}}},
    {"required": ["importacao"]},
]

ESCALA = objeto(
    {
        "porto_id": TEXTO,
        "navio": objeto(
            {
                "nome": TEXTO,
                "comprimento_m": ou_nulo(POSITIVO),
                "capacidade": ou_nulo(POSITIVO),
                "imo": ou_nulo({"bsonType": "string", "pattern": "^[0-9]{7}$"}),
                "boca_m": ou_nulo(POSITIVO),
                "arqueacao_bruta": ou_nulo(POSITIVO),
            },
            opcionais=("capacidade", "imo", "boca_m", "arqueacao_bruta"),
        ),
        "calado_m": ou_nulo(POSITIVO),
        "carga": objeto(
            {
                "tipo": ou_nulo(TIPO_CARGA),
                "volume": ou_nulo(POSITIVO),
                "origem": {"bsonType": "string"},
                "destino": {"bsonType": "string"},
            }
        ),
        "tipo_de_atracacao": {"enum": list(TipoDeAtracacao)},
        "anuencias": {"bsonType": "array", "uniqueItems": True, "items": {"enum": list(Anuente)}},
        "chegada_prevista": ou_nulo(DATA),
        "chegou_em": DATA,
        "na_fila_desde": DATA,
        "situacao": {"enum": list(SituacaoDaEscala)},
        "atracacao": ATRACACAO,
        # Berços por onde o navio já passou nesta escala
        "atracacoes_anteriores": {"bsonType": "array", "items": ATRACACAO},
        "registros": {"bsonType": "array", "items": REGISTRO},
        "importacao": IMPORTACAO,
        # A chegada prevista antes da última mudança, para o alerta
        "previsao_anterior": objeto({"chegada": DATA, "mudou_em": DATA}),
    },
    opcionais=(
        "tipo_de_atracacao",
        "anuencias",
        "chegada_prevista",
        "chegou_em",
        "na_fila_desde",
        "atracacao",
        "atracacoes_anteriores",
        "registros",
        "importacao",
        "previsao_anterior",
    ),
) | {
    "anyOf": COMPLETA_OU_HISTORICO,
    # A situação e a atracação precisam contar a mesma história
    "oneOf": [
        {
            "properties": {
                "situacao": {"enum": [SituacaoDaEscala.ESPERADA]},
                "chegada_prevista": DATA,
            },
            "required": ["chegada_prevista"],
            "not": {"anyOf": [{"required": ["chegou_em"]}, {"required": ["atracacao"]}]},
        },
        {
            "properties": {"situacao": {"enum": [SituacaoDaEscala.NA_FILA]}},
            "anyOf": CHEGADA_OU_IMPORTACAO,
            "not": {"required": ["atracacao"]},
        },
        {
            "properties": {"situacao": {"enum": [SituacaoDaEscala.CANCELADA]}},
            "not": {"required": ["atracacao"]},
        },
        {
            "properties": {
                "situacao": {"enum": [SituacaoDaEscala.ATRACADA]},
                "atracacao": {"properties": {"fim": {"bsonType": "null"}}},
            },
            "required": ["atracacao"],
            "anyOf": CHEGADA_OU_IMPORTACAO,
        },
        {
            "properties": {
                "situacao": {"enum": [SituacaoDaEscala.CONCLUIDA]},
            },
            "required": ["atracacao"],
            "allOf": [{"anyOf": CHEGADA_OU_IMPORTACAO}, {"anyOf": SAIDA_OU_IMPORTACAO}],
        },
    ],
}

# O `_id` é o número IMO, que acompanha o casco mesmo se o navio mudar de nome
NAVIO = objeto(
    {
        "_id": {"bsonType": "string", "pattern": "^[0-9]{7}$"},
        "nome": TEXTO,
        "comprimento_m": ou_nulo(POSITIVO),
        "capacidade": ou_nulo(POSITIVO),
        "boca_m": ou_nulo(POSITIVO),
        "arqueacao_bruta": ou_nulo(POSITIVO),
        "bandeira": ou_nulo(TEXTO),
        "cadastrado_em": DATA,
    },
    opcionais=("capacidade", "boca_m", "arqueacao_bruta", "bandeira"),
)

IMPORTACAO_DO_PORTO = objeto(
    {
        "_id": TEXTO,
        "proxima_em": DATA,
        "atualizada_em": DATA,
        "falhou_em": DATA,
        # Primeiro e último dia de chegadas que os dados abertos cobrem por completo
        "historico_de": DIA,
        "historico_ate": DIA,
    },
    opcionais=("atualizada_em", "falhou_em", "historico_de", "historico_ate"),
)

USUARIO = objeto(
    {
        "nome_usuario": TEXTO,
        "email": ou_nulo(TEXTO),
        "google_id": ou_nulo(TEXTO),
        "senha_hash": ou_nulo(TEXTO),  # nulo em quem só entra com o Google
        "senha_definida_em": DATA,
        "perfil": {"enum": list(Perfil)},
        "porto_id": ou_nulo(TEXTO),
        "ativo": BOOLEANO,
        "criado_em": DATA,
        "foto_em": ou_nulo(DATA),
        # Quem saiu antes de o token expirar
        "sessoes_encerradas": {
            "bsonType": "array",
            "items": objeto({"codigo": TEXTO, "expira_em": DATA}),
        },
    },
    opcionais=(
        "email",
        "google_id",
        "foto_em",
        "sessoes_encerradas",
    ),  # as contas mais antigas não têm
) | {
    "anyOf": [
        {"properties": {"perfil": {"enum": [Perfil.ADMINISTRADOR, *PERFIS_DE_CONSULTA]}}},
        {"properties": {"porto_id": TEXTO}},
    ]
}

# O `_id` é o do usuário
FOTO = objeto({"_id": ID, "imagem": {"bsonType": "binData"}, "enviada_em": DATA})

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

# Um e-mail à espera do link. Sem `usuario_id`, é de quem ainda vai criar a conta
CADASTRO = objeto(
    {"email": TEXTO, "token_hash": TEXTO, "criada_em": DATA, "usuario_id": ID},
    opcionais=("usuario_id",),
)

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

RELATORIO = objeto(
    {
        "usuario_id": ID,
        "porto_id": TEXTO,
        "porto_nome": TEXTO,
        "visita": ou_nulo(ID),  # separa os visitantes, que usam a mesma conta
        # Dias, não instantes: o MongoDB só tem data com hora
        "de": DIA,
        "ate": DIA,
        "situacao": {"enum": list(SituacaoDoRelatorio)},
        "pedido_em": DATA,
        "concluido_em": DATA,
        "tentativas": QUANTIDADE,
        "visto": BOOLEANO,
        "navios": QUANTIDADE,
        "motivo_da_falha": TEXTO,
        "arquivo": {"bsonType": "binData"},
    },
    opcionais=("visita", "concluido_em", "navios", "motivo_da_falha", "arquivo"),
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
                [("porto_id", ASCENDING), ("chegou_em", DESCENDING), ("_id", DESCENDING)],
                name="chegadas_do_porto",
            ),
            # Uma viagem anunciada nunca vira duas escalas
            IndexModel(
                [("porto_id", ASCENDING), ("importacao.chaves", ASCENDING)],
                name="viagem_unica_no_porto",
                unique=True,
                partialFilterExpression={"importacao": {"$exists": True}},
            ),
        ],
    ),
    "navios": (NAVIO, []),
    "importacoes": (IMPORTACAO_DO_PORTO, []),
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
            IndexModel(
                "google_id",
                name="google_unico",
                unique=True,
                partialFilterExpression={"google_id": {"$type": "string"}},
            ),
        ],
    ),
    "fotos": (FOTO, []),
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
    "cadastros": (
        CADASTRO,
        [
            IndexModel("criada_em", name="expiracao", expireAfterSeconds=VALIDADE_DO_CADASTRO_S),
            IndexModel("token_hash", name="token_unico", unique=True),
            IndexModel("email", name="pedidos_do_email"),
        ],
    ),
    "relatorios": (
        RELATORIO,
        [
            IndexModel("pedido_em", name="expiracao", expireAfterSeconds=RETENCAO_DE_RELATORIOS_S),
            IndexModel(
                [("usuario_id", ASCENDING), ("pedido_em", DESCENDING)],
                name="relatorios_do_usuario",
            ),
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
