"""Montagem dos serviços e do usuário da sessão, o papel do contêiner do Spring."""

from typing import Annotated

from fastapi import Cookie, Depends, Request
from pymongo.database import Database

from app.banco import Banco, Documento
from app.config import Config
from app.dominio.usuario import PERFIS_DE_CONSULTA, Perfil
from app.integracoes.fila import FilaDeRelatorios
from app.repositorios.acessos import RepositorioDeAcessos
from app.repositorios.bercos import RepositorioDeBercos
from app.repositorios.cadastros import RepositorioDeCadastros
from app.repositorios.escalas import RepositorioDeEscalas
from app.repositorios.fotos import RepositorioDeFotos
from app.repositorios.importacoes import RepositorioDeImportacoes
from app.repositorios.navios import RepositorioDeNavios
from app.repositorios.portos import RepositorioDePortos
from app.repositorios.recuperacoes import RepositorioDeRecuperacoes
from app.repositorios.relatorios import RepositorioDeRelatorios, Solicitante
from app.repositorios.usuarios import RepositorioDeUsuarios
from app.servicos.alertas import ServicoDeAlertas
from app.servicos.bercos import ServicoDeBercos
from app.servicos.confirmacao import ConfirmacaoDeEmail
from app.servicos.consultas import ServicoDeConsultas
from app.servicos.conta import ServicoDaPropriaConta
from app.servicos.contas import ServicoDeContas
from app.servicos.erros import NaoEncontrado, SemPermissao
from app.servicos.google import ServicoDoGoogle
from app.servicos.importacao import ServicoDeImportacao
from app.servicos.operacao import ServicoDeOperacao
from app.servicos.plano import ServicoDePlano
from app.servicos.relatorios import ServicoDeRelatorios
from app.servicos.robos import ProtecaoContraRobos
from app.servicos.sessao import Origem, ServicoDeSessao
from app.servicos.situacao import ServicoDeSituacao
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


def obter_servico_de_consultas(banco: Banco, request: Request) -> ServicoDeConsultas:
    return ServicoDeConsultas(
        RepositorioDeEscalas(banco),
        RepositorioDeBercos(banco),
        request.app.state.previsoes,
        RepositorioDeImportacoes(banco),
    )


def obter_servico_de_operacao(banco: Banco, request: Request) -> ServicoDeOperacao:
    return ServicoDeOperacao(
        RepositorioDeEscalas(banco),
        RepositorioDeBercos(banco),
        request.app.state.previsoes,
        RepositorioDeNavios(banco),
    )


def obter_servico_de_importacao(banco: Banco, request: Request) -> ServicoDeImportacao:
    return ServicoDeImportacao(
        RepositorioDeImportacoes(banco),
        RepositorioDeEscalas(banco),
        RepositorioDeNavios(banco),
        RepositorioDeBercos(banco),
        request.app.state.listas,
    )


def obter_servico_de_plano(banco: Banco) -> ServicoDePlano:
    return ServicoDePlano(RepositorioDeEscalas(banco), RepositorioDeBercos(banco))


def obter_servico_de_alertas(
    banco: Banco,
    planos: Annotated[ServicoDePlano, Depends(obter_servico_de_plano)],
    request: Request,
) -> ServicoDeAlertas:
    return ServicoDeAlertas(planos, RepositorioDeEscalas(banco), request.app.state.previsoes)


def obter_servico_de_bercos(banco: Banco) -> ServicoDeBercos:
    return ServicoDeBercos(RepositorioDeBercos(banco), RepositorioDeEscalas(banco))


def obter_servico_de_situacao(request: Request) -> ServicoDeSituacao:
    return request.app.state.situacao


Situacoes = Annotated[ServicoDeSituacao, Depends(obter_servico_de_situacao)]
Portos = Annotated[RepositorioDePortos, Depends(obter_portos)]
Consultas = Annotated[ServicoDeConsultas, Depends(obter_servico_de_consultas)]
Operacao = Annotated[ServicoDeOperacao, Depends(obter_servico_de_operacao)]
Importacoes = Annotated[ServicoDeImportacao, Depends(obter_servico_de_importacao)]
Planos = Annotated[ServicoDePlano, Depends(obter_servico_de_plano)]
Alertas = Annotated[ServicoDeAlertas, Depends(obter_servico_de_alertas)]
Bercos = Annotated[ServicoDeBercos, Depends(obter_servico_de_bercos)]
Sessoes = Annotated[ServicoDeSessao, Depends(obter_servico_de_sessao)]
Usuarios = Annotated[ServicoDeUsuarios, Depends(obter_servico_de_usuarios)]


def obter_protecao_contra_robos(request: Request) -> ProtecaoContraRobos:
    return ProtecaoContraRobos(request.app.state.recaptcha)


Robos = Annotated[ProtecaoContraRobos, Depends(obter_protecao_contra_robos)]


def obter_confirmacao_de_email(
    banco: Banco, config: Annotated[Config, Depends(obter_config)], request: Request
) -> ConfirmacaoDeEmail:
    return ConfirmacaoDeEmail(
        RepositorioDeUsuarios(banco),
        RepositorioDeCadastros(banco),
        request.app.state.correio,
        config.site_url,
    )


Confirmacao = Annotated[ConfirmacaoDeEmail, Depends(obter_confirmacao_de_email)]


def obter_servico_de_contas(
    banco: Banco,
    usuarios: Usuarios,
    robos: Robos,
    confirmacao: Confirmacao,
    config: Annotated[Config, Depends(obter_config)],
    request: Request,
) -> ServicoDeContas:
    return ServicoDeContas(
        usuarios,
        RepositorioDeUsuarios(banco),
        confirmacao,
        RepositorioDeRecuperacoes(banco),
        robos,
        request.app.state.correio,
        config.site_url,
    )


def obter_servico_do_google(
    banco: Banco, usuarios: Usuarios, sessoes: Sessoes, request: Request
) -> ServicoDoGoogle:
    return ServicoDoGoogle(
        request.app.state.google, RepositorioDeUsuarios(banco), usuarios, sessoes
    )


EntradaPeloGoogle = Annotated[ServicoDoGoogle, Depends(obter_servico_do_google)]
Contas = Annotated[ServicoDeContas, Depends(obter_servico_de_contas)]


def obter_servico_da_propria_conta(
    banco: Banco, usuarios: Usuarios, sessoes: Sessoes, confirmacao: Confirmacao
) -> ServicoDaPropriaConta:
    return ServicoDaPropriaConta(
        RepositorioDeUsuarios(banco),
        RepositorioDeFotos(banco),
        RepositorioDeRecuperacoes(banco),
        RepositorioDeRelatorios(banco),
        usuarios,
        confirmacao,
        RepositorioDeCadastros(banco),
        sessoes,
    )


PropriaConta = Annotated[ServicoDaPropriaConta, Depends(obter_servico_da_propria_conta)]


def montar_servico_de_relatorios(
    banco: Database[Documento], fila: FilaDeRelatorios | None
) -> ServicoDeRelatorios:
    """Também usada pelo consumidor da fila, que roda fora da API."""
    return ServicoDeRelatorios(
        RepositorioDeRelatorios(banco),
        RepositorioDeEscalas(banco),
        RepositorioDeImportacoes(banco),
        fila,
    )


def obter_servico_de_relatorios(banco: Banco, request: Request) -> ServicoDeRelatorios:
    return montar_servico_de_relatorios(banco, request.app.state.fila)


def processa_na_api(config: Annotated[Config, Depends(obter_config)]) -> bool:
    return config.na_vercel


Relatorios = Annotated[ServicoDeRelatorios, Depends(obter_servico_de_relatorios)]
ProcessaNaApi = Annotated[bool, Depends(processa_na_api)]


def usuario_atual(
    sessoes: Sessoes,
    token: Annotated[str | None, Cookie(alias=COOKIE_DA_SESSAO, include_in_schema=False)] = None,
) -> Documento:
    return sessoes.usuario_do_token(token)


UsuarioAtual = Annotated[Documento, Depends(usuario_atual)]


def conta_alteravel(usuario: UsuarioAtual) -> Documento:
    """Quem está conectado, menos o visitante: todas as visitas dividem a mesma conta."""
    if usuario["perfil"] == Perfil.VISITANTE:
        raise SemPermissao("A conta da demonstração é de todos e não pode ser alterada.")
    return usuario


ContaAlteravel = Annotated[Documento, Depends(conta_alteravel)]


def administrador_atual(usuario: UsuarioAtual) -> Documento:
    if usuario["perfil"] != Perfil.ADMINISTRADOR:
        raise SemPermissao("Só administradores têm acesso.")
    return usuario


AdministradorAtual = Annotated[Documento, Depends(administrador_atual)]


def solicitante_atual(usuario: UsuarioAtual, request: Request) -> Solicitante:
    """Dono dos relatórios. O visitante pode pedi-los, com limite; o perfil de consulta, não."""
    if usuario["perfil"] != Perfil.VISITANTE and request.method not in METODOS_DE_CONSULTA:
        _conferir_se_opera(usuario)
    return Solicitante(usuario["_id"], usuario["visita"])


SolicitanteAtual = Annotated[Solicitante, Depends(solicitante_atual)]


def _conferir_se_opera(usuario: Documento) -> None:
    if usuario["perfil"] == Perfil.VISITANTE:
        raise SemPermissao("Na demonstração, você pode ver tudo, mas não alterar.")
    if usuario["perfil"] in PERFIS_DE_CONSULTA:
        raise SemPermissao("Sua conta é só para consulta. Peça acesso a um administrador.")


def porto_visivel(porto_id: str, usuario: UsuarioAtual, portos: Portos) -> Documento:
    """Porto da URL, se o usuário puder vê-lo. O operador só vê o próprio.

    Não confere se ele pode alterar o porto: para isso, use `PortoPermitido`.
    """
    if usuario["perfil"] == Perfil.OPERADOR and usuario["porto_id"] != porto_id:
        raise SemPermissao("Você não tem acesso a este porto.")
    porto = portos.por_id(porto_id)
    if porto is None:
        raise NaoEncontrado("Porto não encontrado.")
    return porto


PortoVisivel = Annotated[Documento, Depends(porto_visivel)]


def porto_permitido(porto: PortoVisivel, request: Request, usuario: UsuarioAtual) -> Documento:
    """Porto da URL, em que os perfis de consulta não alteram nada.

    Essa regra fica aqui, e não em cada rota, para valer também nas que forem criadas depois.
    """
    if request.method not in METODOS_DE_CONSULTA:
        _conferir_se_opera(usuario)
    return porto


PortoPermitido = Annotated[Documento, Depends(porto_permitido)]
