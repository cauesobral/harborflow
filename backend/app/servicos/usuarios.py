from datetime import datetime

from bson import ObjectId
from pymongo.errors import DuplicateKeyError

from app.banco import Documento
from app.dominio.usuario import Perfil, normalizar_nome
from app.repositorios.portos import RepositorioDePortos
from app.repositorios.usuarios import RepositorioDeUsuarios
from app.seguranca import gerar_hash
from app.servicos.erros import Conflito, DadosInvalidos, NaoEncontrado

EMAIL_REPETIDO = "Já existe um usuário com este e-mail."


def _email_repetido(erro: DuplicateKeyError) -> bool:
    return "email" in (erro.details or {}).get("keyPattern", {})


class ServicoDeUsuarios:
    def __init__(self, usuarios: RepositorioDeUsuarios, portos: RepositorioDePortos) -> None:
        self._usuarios = usuarios
        self._portos = portos

    def listar(self) -> list[Documento]:
        return self._usuarios.listar()

    def criar(
        self,
        nome: str,
        senha: str | None,
        perfil: Perfil,
        porto_id: str | None,
        agora: datetime,
        *,
        email: str | None = None,
        google_id: str | None = None,
    ) -> Documento:
        """Sem senha, a conta só entra com o Google, até a pessoa definir uma pela recuperação."""
        nome_usuario = normalizar_nome(nome)
        usuario = {
            "nome_usuario": nome_usuario,
            "email": email,
            "google_id": google_id,
            **self._senha(senha, agora),
            "perfil": perfil,
            "porto_id": self._porto_do_perfil(perfil, porto_id),
            "ativo": True,
            "criado_em": agora,
        }
        try:
            return self._usuarios.inserir(usuario)
        except DuplicateKeyError as erro:
            if _email_repetido(erro):
                raise Conflito(EMAIL_REPETIDO) from erro
            raise Conflito("Já existe um usuário chamado {nome}.", nome=nome_usuario) from erro

    def alterar(
        self,
        usuario_id: ObjectId,
        autor_id: ObjectId,
        agora: datetime,
        *,
        email: str | None = None,
        senha: str | None = None,
        perfil: Perfil | None = None,
        porto_id: str | None = None,
        ativo: bool | None = None,
    ) -> Documento:
        """Altera os campos informados; None mantém o valor atual."""
        atual = self._usuarios.por_id(usuario_id)
        if atual is None:
            raise NaoEncontrado("Usuário não encontrado.")
        perfil_novo = perfil or Perfil(atual["perfil"])
        if usuario_id == autor_id and (ativo is False or perfil_novo != atual["perfil"]):
            # Evita que o último administrador fique trancado para fora
            raise Conflito("Você não pode desativar a própria conta nem mudar o próprio perfil.")
        if perfil_novo != atual["perfil"] and Perfil.VISITANTE in (perfil_novo, atual["perfil"]):
            # As sessões de visitante são abertas sem senha e ganhariam o novo perfil
            raise Conflito("O perfil de visitante não pode ser trocado. Crie outro usuário.")

        campos: Documento = {
            "perfil": perfil_novo,
            "porto_id": self._porto_do_perfil(perfil_novo, porto_id or atual["porto_id"]),
        }
        if senha is not None:
            campos |= self._senha(senha, agora)
        if ativo is not None:
            campos["ativo"] = ativo
        if email is not None:
            campos["email"] = email
        try:
            alterado = self._usuarios.alterar(usuario_id, campos)
        except DuplicateKeyError as erro:
            raise Conflito(EMAIL_REPETIDO) from erro
        if alterado is None:
            raise NaoEncontrado("Usuário não encontrado.")
        return alterado

    def redefinir_senha(
        self, usuario_id: ObjectId, senha: str, agora: datetime, *, desligar_google: bool = False
    ) -> Documento:
        """Troca a senha, o que encerra as sessões abertas."""
        campos = self._senha(senha, agora)
        if desligar_google:
            campos["google_id"] = None
        alterado = self._usuarios.alterar(usuario_id, campos)
        if alterado is None:
            raise NaoEncontrado("Usuário não encontrado.")
        return alterado

    def _porto_do_perfil(self, perfil: Perfil, porto_id: str | None) -> str | None:
        if perfil != Perfil.OPERADOR:
            return None
        if porto_id is None:
            raise DadosInvalidos("O operador precisa de um porto.")
        if not self._portos.existe(porto_id):
            raise DadosInvalidos("O porto {porto} não existe.", porto=porto_id)
        return porto_id

    @staticmethod
    def _senha(senha: str | None, agora: datetime) -> Documento:
        # Sem frações: a emissão do JWT só tem segundos, e as duas datas são comparadas
        return {
            "senha_hash": gerar_hash(senha) if senha is not None else None,
            "senha_definida_em": agora.replace(microsecond=0),
        }
