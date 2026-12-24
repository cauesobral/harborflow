from bson import ObjectId
from pymongo.errors import DuplicateKeyError

from app.banco import Documento
from app.repositorios.bercos import RepositorioDeBercos
from app.repositorios.escalas import RepositorioDeEscalas
from app.servicos.conversao import com_andamento
from app.servicos.erros import Conflito, NaoEncontrado

NOME_REPETIDO = "Já existe um berço com este identificador no porto."


class ServicoDeBercos:
    def __init__(self, bercos: RepositorioDeBercos, escalas: RepositorioDeEscalas) -> None:
        self._bercos = bercos
        self._escalas = escalas

    def listar(self, porto_id: str) -> list[Documento]:
        """Berços com a escala atracada em cada um. A ocupação vem sempre das escalas."""
        atracadas = self._escalas.atracadas_por_berco(porto_id)
        return [
            {**berco, "escala": escala and com_andamento(escala)}
            for berco in self._bercos.listar(porto_id)
            for escala in [atracadas.get(berco["_id"])]
        ]

    def criar(self, porto_id: str, dados: Documento) -> Documento:
        try:
            return self._bercos.inserir({"porto_id": porto_id, **dados})
        except DuplicateKeyError as erro:
            raise Conflito(NOME_REPETIDO) from erro

    def alterar(self, porto_id: str, berco_id: ObjectId, campos: Documento) -> Documento:
        atual = self._bercos.por_id(porto_id, berco_id)
        if atual is None:
            raise NaoEncontrado("Berço não encontrado.")
        if not campos:
            return atual
        if campos.get("em_manutencao") and self._escalas.usa_berco(
            porto_id, berco_id, so_atracadas=True
        ):
            raise Conflito("Libere o berço antes de colocá-lo em manutenção.")
        try:
            alterado = self._bercos.alterar(porto_id, berco_id, campos)
        except DuplicateKeyError as erro:
            raise Conflito(NOME_REPETIDO) from erro
        if alterado is None:
            raise NaoEncontrado("Berço não encontrado.")
        return alterado

    def excluir(self, porto_id: str, berco_id: ObjectId) -> None:
        # O MongoDB não tem chave estrangeira: quem protege o histórico é esta verificação
        if self._escalas.usa_berco(porto_id, berco_id):
            raise Conflito("O berço tem atracações registradas. Coloque-o em manutenção.")
        if not self._bercos.excluir(porto_id, berco_id):
            raise NaoEncontrado("Berço não encontrado.")
