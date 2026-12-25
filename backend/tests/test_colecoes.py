from datetime import UTC, datetime
from typing import Any

import pytest
from bson import ObjectId
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, WriteError

from app.banco import Documento
from app.colecoes import preparar_banco

AGORA = datetime(2026, 1, 1, 12, tzinfo=UTC)


@pytest.fixture
def pronto(banco: Database[Documento]) -> Database[Documento]:
    preparar_banco(banco)
    return banco


def escala(**campos: Any) -> Documento:
    return {
        "porto_id": "santos",
        "navio": {"nome": "MSC Aurora", "comprimento_m": 300.0, "capacidade": 6000.0},
        "calado_m": 12.5,
        "carga": {
            "tipo": "GRANEL_SOLIDO",
            "volume": 4800.0,
            "origem": "Santos",
            "destino": "Roterdã",
        },
        "chegou_em": AGORA,
        "situacao": "NA_FILA",
        **campos,
    }


def atracacao(berco_id: ObjectId, fim: datetime | None = None) -> Documento:
    return {
        "berco_id": berco_id,
        "berco_identificador": "B1",
        "inicio": AGORA,
        "fim": fim,
        "operador_id": ObjectId(),
        "politica": "ORDEM_DE_CHEGADA",
    }


def usuario(**campos: Any) -> Documento:
    return {
        "nome_usuario": "marina",
        "senha_hash": "$argon2id$exemplo",
        "senha_definida_em": AGORA,
        "perfil": "OPERADOR",
        "porto_id": "paranagua",
        "ativo": True,
        "criado_em": AGORA,
        **campos,
    }


def test_preparar_cria_as_colecoes(pronto: Database[Documento]) -> None:
    assert set(pronto.list_collection_names()) == {
        "portos",
        "bercos",
        "escalas",
        "fotos",
        "usuarios",
        "acessos",
        "previsoes",
        "recuperacoes",
        "cadastros",
        "relatorios",
        "navios",
        "importacoes",
    }


def test_preparar_pode_rodar_de_novo_sem_perder_dados(pronto: Database[Documento]) -> None:
    pronto["escalas"].insert_one(escala())

    preparar_banco(pronto)

    assert pronto["escalas"].count_documents({}) == 1


def test_um_berco_nao_recebe_dois_navios_ao_mesmo_tempo(pronto: Database[Documento]) -> None:
    berco_id = ObjectId()
    ativa = escala(situacao="ATRACADA", atracacao=atracacao(berco_id))
    pronto["escalas"].insert_one(ativa)

    with pytest.raises(DuplicateKeyError):
        pronto["escalas"].insert_one(escala(situacao="ATRACADA", atracacao=atracacao(berco_id)))


def test_berco_liberado_pode_receber_outro_navio(pronto: Database[Documento]) -> None:
    berco_id = ObjectId()
    concluida = {"situacao": "CONCLUIDA", "atracacao": atracacao(berco_id, fim=AGORA)}
    pronto["escalas"].insert_many([escala(**concluida), escala(**concluida)])

    pronto["escalas"].insert_one(escala(situacao="ATRACADA", atracacao=atracacao(berco_id)))

    assert pronto["escalas"].count_documents({"atracacao.berco_id": berco_id}) == 3


@pytest.mark.parametrize(
    "campos",
    [
        {"calado_m": 0},
        {"calado_m": "12.5"},
        {"situacao": "PERDIDA"},
        {"tipo_de_atracacao": "URGENTE"},
        {"anuencias": ["IBAMA"]},
        {"situacao": "ATRACADA"},
        {"situacao": "ESPERADA"},
        {"situacao": "ESPERADA", "chegada_prevista": AGORA},
        {"situacao": "NA_FILA", "atracacao": atracacao(ObjectId())},
        {"situacao": "ATRACADA", "atracacao": atracacao(ObjectId(), fim=AGORA)},
        {"situacao": "CONCLUIDA", "atracacao": atracacao(ObjectId())},
    ],
)
def test_escala_incoerente_e_recusada(pronto: Database[Documento], campos: Documento) -> None:
    with pytest.raises(WriteError, match="failed validation"):
        pronto["escalas"].insert_one(escala(**campos))


def test_berco_tem_identificador_unico_por_porto(pronto: Database[Documento]) -> None:
    def berco(porto_id: str) -> Documento:
        return {
            "porto_id": porto_id,
            "identificador": "B1",
            "comprimento_max_m": 320.0,
            "tipos_carga": ["GRANEL_SOLIDO"],
            "em_manutencao": False,
        }

    pronto["bercos"].insert_many([berco("santos"), berco("paranagua")])

    with pytest.raises(DuplicateKeyError):
        pronto["bercos"].insert_one(berco("santos"))


def test_nome_de_usuario_e_unico(pronto: Database[Documento]) -> None:
    pronto["usuarios"].insert_one(usuario())

    with pytest.raises(DuplicateKeyError):
        pronto["usuarios"].insert_one(usuario())


def test_so_administrador_fica_sem_porto(pronto: Database[Documento]) -> None:
    pronto["usuarios"].insert_one(
        usuario(nome_usuario="admin", perfil="ADMINISTRADOR", porto_id=None)
    )

    with pytest.raises(WriteError, match="failed validation"):
        pronto["usuarios"].insert_one(usuario(porto_id=None))


def test_acessos_expiram_em_90_dias(pronto: Database[Documento]) -> None:
    indices = pronto["acessos"].index_information()

    assert [i["expireAfterSeconds"] for i in indices.values() if "expireAfterSeconds" in i] == [
        90 * 24 * 60 * 60
    ]


def test_previsao_e_unica_por_porto_e_hora(pronto: Database[Documento]) -> None:
    def previsao() -> Documento:
        return {"porto_id": "santos", "hora": AGORA, "clima": None, "mare": None}

    pronto["previsoes"].insert_one(previsao())

    with pytest.raises(DuplicateKeyError):
        pronto["previsoes"].insert_one(previsao())
