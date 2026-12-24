from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, status

from app.dependencias import Acessos, AdministradorAtual, Usuarios, administrador_atual
from app.esquemas.comum import IdRecebido
from app.esquemas.usuarios import AcessoSaida, UsuarioAlteracao, UsuarioEntrada, UsuarioSaida

rotas = APIRouter(tags=["usuários"], dependencies=[Depends(administrador_atual)])


@rotas.get("/usuarios", response_model=list[UsuarioSaida])
def listar_usuarios(usuarios: Usuarios) -> Any:
    return usuarios.listar()


@rotas.post("/usuarios", response_model=UsuarioSaida, status_code=status.HTTP_201_CREATED)
def criar_usuario(entrada: UsuarioEntrada, usuarios: Usuarios) -> Any:
    return usuarios.criar(
        entrada.nome_usuario,
        entrada.senha.get_secret_value(),
        entrada.perfil,
        entrada.porto_id,
        datetime.now(UTC),
    )


@rotas.patch("/usuarios/{usuario_id}", response_model=UsuarioSaida)
def alterar_usuario(
    usuario_id: IdRecebido,
    entrada: UsuarioAlteracao,
    autor: AdministradorAtual,
    usuarios: Usuarios,
) -> Any:
    """Altera os campos informados. Trocar a senha encerra as sessões abertas do usuário."""
    return usuarios.alterar(
        usuario_id,
        autor["_id"],
        datetime.now(UTC),
        senha=entrada.senha.get_secret_value() if entrada.senha else None,
        perfil=entrada.perfil,
        porto_id=entrada.porto_id,
        ativo=entrada.ativo,
    )


@rotas.get("/acessos", response_model=list[AcessoSaida])
def listar_acessos(
    acessos: Acessos,
    usuario_id: IdRecebido | None = None,
    pagina: Annotated[int, Query(ge=1, le=10_000)] = 1,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
) -> Any:
    """Entradas, falhas e saídas dos últimos 90 dias, das mais recentes para as mais antigas."""
    return acessos.listar(usuario_id, (pagina - 1) * limite, limite)
