"""Montagem dos serviços e do usuário da sessão, o papel do contêiner do Spring."""

from typing import Annotated

from fastapi import Cookie, Depends, Request

from app.banco import Banco, Documento
from app.config import Config
from app.dominio.usuario import Perfil
from app.repositorios.acessos import RepositorioDeAcessos
from app.repositorios.portos import RepositorioDePortos
from app.repositorios.usuarios import RepositorioDeUsuarios
from app.servicos.erros import SemPermissao
from app.servicos.sessao import Origem, ServicoDeSessao
from app.servicos.usuarios import ServicoDeUsuarios

COOKIE_DA_SESSAO = "sessao"
NAVEGADOR_MAX = 300


def obter_config(request: Request) -> Config:
    return request.app.state.config


def obter_origem(request: Request) -> Origem:
    navegador = request.headers.get("user-agent")
    return Origem(
        ip=request.client.host if request.client else None,
        navegador=navegador[:NAVEGADOR_MAX] if navegador else None,
    )


def obter_acessos(banco: Banco) -> RepositorioDeAcessos:
    return RepositorioDeAcessos(banco)


Acessos = Annotated[RepositorioDeAcessos, Depends(obter_acessos)]
OrigemDaRequisicao = Annotated[Origem, Depends(obter_origem)]


def obter_servico_de_sessao(
    banco: Banco, acessos: Acessos, config: Annotated[Config, Depends(obter_config)]
) -> ServicoDeSessao:
    return ServicoDeSessao(
        RepositorioDeUsuarios(banco), acessos, config.jwt_segredo.get_secret_value()
    )


def obter_servico_de_usuarios(banco: Banco) -> ServicoDeUsuarios:
    return ServicoDeUsuarios(RepositorioDeUsuarios(banco), RepositorioDePortos(banco))


Sessoes = Annotated[ServicoDeSessao, Depends(obter_servico_de_sessao)]
Usuarios = Annotated[ServicoDeUsuarios, Depends(obter_servico_de_usuarios)]


def usuario_atual(
    sessoes: Sessoes,
    token: Annotated[str | None, Cookie(alias=COOKIE_DA_SESSAO, include_in_schema=False)] = None,
) -> Documento:
    return sessoes.usuario_do_token(token)


UsuarioAtual = Annotated[Documento, Depends(usuario_atual)]


def administrador_atual(usuario: UsuarioAtual) -> Documento:
    if usuario["perfil"] != Perfil.ADMINISTRADOR:
        raise SemPermissao("Só administradores têm acesso.")
    return usuario


AdministradorAtual = Annotated[Documento, Depends(administrador_atual)]
