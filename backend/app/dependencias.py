"""Montagem dos serviços e do usuário da sessão, o papel do contêiner do Spring."""

from typing import Annotated

from fastapi import Cookie, Depends, Request

from app.banco import Banco, Documento
from app.config import Config
from app.dominio.usuario import Perfil
from app.repositorios.acessos import RepositorioDeAcessos
from app.repositorios.bercos import RepositorioDeBercos
from app.repositorios.escalas import RepositorioDeEscalas
from app.repositorios.portos import RepositorioDePortos
from app.repositorios.usuarios import RepositorioDeUsuarios
from app.servicos.bercos import ServicoDeBercos
from app.servicos.erros import NaoEncontrado, SemPermissao
from app.servicos.operacao import ServicoDeOperacao
from app.servicos.sessao import Origem, ServicoDeSessao
from app.servicos.usuarios import ServicoDeUsuarios

COOKIE_DA_SESSAO = "sessao"
NAVEGADOR_MAX = 300
METODOS_DE_CONSULTA = {"GET", "HEAD"}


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


def obter_portos(banco: Banco) -> RepositorioDePortos:
    return RepositorioDePortos(banco)


def obter_servico_de_operacao(banco: Banco, request: Request) -> ServicoDeOperacao:
    return ServicoDeOperacao(
        RepositorioDeEscalas(banco), RepositorioDeBercos(banco), request.app.state.previsoes
    )


def obter_servico_de_bercos(banco: Banco) -> ServicoDeBercos:
    return ServicoDeBercos(RepositorioDeBercos(banco), RepositorioDeEscalas(banco))


Portos = Annotated[RepositorioDePortos, Depends(obter_portos)]
Operacao = Annotated[ServicoDeOperacao, Depends(obter_servico_de_operacao)]
Bercos = Annotated[ServicoDeBercos, Depends(obter_servico_de_bercos)]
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


def porto_permitido(
    porto_id: str, request: Request, usuario: UsuarioAtual, portos: Portos
) -> Documento:
    """Porto da URL, se o usuário puder acessá-lo.

    O operador só acessa o próprio, e o visitante só consulta. A regra do visitante fica aqui,
    e não em cada rota, para valer também nas que forem criadas depois.
    """
    if usuario["perfil"] == Perfil.VISITANTE and request.method not in METODOS_DE_CONSULTA:
        raise SemPermissao("Na demonstração, você pode ver tudo, mas não alterar.")
    if usuario["perfil"] == Perfil.OPERADOR and usuario["porto_id"] != porto_id:
        raise SemPermissao("Você não tem acesso a este porto.")
    porto = portos.por_id(porto_id)
    if porto is None:
        raise NaoEncontrado("Porto não encontrado.")
    return porto


PortoPermitido = Annotated[Documento, Depends(porto_permitido)]
