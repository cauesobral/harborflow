"""As traduções das mensagens. Não precisa do banco."""

import ast
import re
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.mensagens import TRADUCOES, idioma_pedido
from app.rotas.erros import STATUS, registrar_erros
from app.servicos.erros import Conflito
from app.servicos.operacao import ANUENTES, MOTIVOS
from app.servicos.planilha import chegadas, estilo, navios, resumo

APP = Path(__file__).parents[1] / "app"
ERROS = {classe.__name__ for classe in STATUS} | {"HorarioInvalido"}
TABELAS = (
    estilo.SITUACOES,
    estilo.CARGAS,
    estilo.UNIDADES,
    navios.TIPOS_DE_ATRACACAO,
    navios.POLITICAS,
    resumo.INDICADORES,
)
CHAVES = re.compile(r"\{\w+\}")


def _mensagens_do_codigo() -> set[str]:
    """O primeiro argumento de cada erro criado no código, também quando é uma constante."""
    mensagens = {*ANUENTES.values(), *MOTIVOS.values()}
    for arquivo in APP.rglob("*.py"):
        arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
        constantes = {
            no.targets[0].id: no.value.value
            for no in arvore.body
            if isinstance(no, ast.Assign)
            and isinstance(no.targets[0], ast.Name)
            and isinstance(no.value, ast.Constant)
        }
        for no in ast.walk(arvore):
            if not isinstance(no, ast.Call):
                continue
            nome = getattr(no.func, "id", getattr(no.func, "attr", None))
            if nome == "_falhar":
                mensagem = no.args[1]
            elif nome in ERROS and no.args:
                mensagem = no.args[0]
            else:
                continue
            if ast.unparse(mensagem) == "str(erro)":
                continue  # repassa um HorarioInvalido, conferido onde é criado
            if isinstance(mensagem, ast.Name):
                mensagens.add(constantes[mensagem.id])
            else:
                assert isinstance(mensagem, ast.Constant), (
                    f"{arquivo.name}:{no.lineno}: passe os valores à parte, sem f-string"
                )
                mensagens.add(mensagem.value)
    return mensagens


def _textos_da_planilha_e_do_email() -> set[str]:
    """O que passa por `t("...")` e o que vem das tabelas da planilha."""
    textos = {
        estilo.NAO_INFORMADO,
        estilo.SEM_REGISTRO,
        navios.ESTIMADO,
        navios.ESCOLHA_MANUAL,
        navios.INFORMADO_PELO_PORTO,
        *chegadas.MESES,
        *(nome for nome, _, _ in navios.COLUNAS),
        *(nome for tabela in TABELAS for nome in tabela.values()),
    }
    for arquivo in (APP / "servicos").rglob("*.py"):
        for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8"))):
            if (
                isinstance(no, ast.Call)
                and getattr(no.func, "id", getattr(no.func, "attr", None)) in ("t", "_t")
                and isinstance(no.args[0], ast.Constant)
            ):
                textos.add(no.args[0].value)
    return textos


@pytest.mark.parametrize("idioma", TRADUCOES)
def test_toda_mensagem_tem_traducao_com_os_mesmos_valores(idioma: str) -> None:
    textos = TRADUCOES[idioma]
    assert set(textos) == _mensagens_do_codigo() | _textos_da_planilha_e_do_email()
    for original, traduzida in textos.items():
        assert set(CHAVES.findall(original)) == set(CHAVES.findall(traduzida)), original


@pytest.mark.parametrize(
    ("cabecalho", "idioma"),
    [
        (None, None),
        ("", None),
        ("pt-BR", None),
        ("en", "en"),
        ("es", "es"),
        ("zh-CN", "zh"),
        ("ar", "ar"),
        ("en-US,en;q=0.9,pt;q=0.8", "en"),
        ("pt-BR,pt;q=0.9,en;q=0.8", None),
        ("fr", None),
    ],
)
def test_idioma_pedido(cabecalho: str | None, idioma: str | None) -> None:
    assert idioma_pedido(cabecalho) == idioma


@pytest.mark.parametrize(
    ("idioma", "esperada"),
    [
        ("pt-BR", "O navio ainda não tem todas as anuências. Faltam: Marinha, Polícia Federal."),
        ("en", "The vessel does not have all clearances yet. Missing: Navy, Federal Police."),
    ],
)
def test_o_erro_sai_no_idioma_da_tela(idioma: str, esperada: str) -> None:
    app = FastAPI()
    registrar_erros(app)

    @app.get("/")
    def falhar() -> None:
        raise Conflito(
            "O navio ainda não tem todas as anuências. Faltam: {orgaos}.",
            orgaos=("Marinha", "Polícia Federal"),
        )

    resposta = TestClient(app).get("/", headers={"Accept-Language": idioma})
    assert resposta.status_code == 409
    assert resposta.json()["detail"] == esperada


def test_um_nome_proprio_nao_e_traduzido_nem_lido_como_modelo() -> None:
    erro = Conflito("O berço está ocupado por {navio}.", navio="MARINHA {x}")
    assert str(erro) == "O berço está ocupado por MARINHA {x}."
