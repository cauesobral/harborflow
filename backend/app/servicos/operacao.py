from collections.abc import Iterator
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from pymongo.errors import DuplicateKeyError

from app.banco import Documento
from app.dominio.berco import Berco
from app.dominio.escala import Anuente, Escala, SituacaoDaEscala
from app.dominio.manobra import manobra_minima
from app.dominio.movimentacao import Evento, HorarioInvalido
from app.dominio.politicas import POLITICAS, NomeDaPolitica
from app.dominio.risco import CondicoesDoPorto, Fonte
from app.repositorios.bercos import RepositorioDeBercos
from app.repositorios.escalas import RepositorioDeEscalas
from app.repositorios.navios import RepositorioDeNavios
from app.servicos.conversao import (
    campos_do_evento,
    com_andamento,
    com_mudanca_na_chegada,
    para_berco,
    para_condicoes,
    para_escala,
    para_linha_do_tempo,
)
from app.servicos.documentos import nova_atracacao, novo_registro
from app.servicos.erros import Conflito, DadosInvalidos, NaoEncontrado
from app.servicos.previsao import ServicoDePrevisao

MOTIVOS = {Fonte.CLIMA: "vento", Fonte.MARE: "maré"}
ANUENTES = {
    Anuente.ANVISA: "Anvisa",
    Anuente.AUTORIDADE_PORTUARIA: "Autoridade Portuária",
    Anuente.MARINHA: "Marinha",
    Anuente.POLICIA_FEDERAL: "Polícia Federal",
    Anuente.RECEITA_FEDERAL: "Receita Federal",
    Anuente.VIGIAGRO: "Vigiagro",
}
# A previsão é a de agora: não serve para julgar uma atracação que aconteceu antes disso
REGISTRO_TARDIO = timedelta(hours=1)


@dataclass(frozen=True, slots=True)
class PedidoDeRegistro:
    """Um evento que já aconteceu. Sem horário, aconteceu agora."""

    evento: Evento
    ocorrido_em: datetime | None
    motivo: str | None
    usuario_id: ObjectId


@dataclass(frozen=True, slots=True)
class PedidoDeCorrecao:
    """O horário certo de um evento já registrado."""

    evento: Evento
    ocorrido_em: datetime
    motivo: str
    usuario_id: ObjectId


@dataclass(frozen=True, slots=True)
class PedidoDeBerco:
    """Levar um navio a um berço, da fila ou de outro berço. Sem horário, aconteceu agora."""

    berco_id: ObjectId
    ocorrido_em: datetime | None
    motivo: str | None
    praticos: int | None
    rebocadores: int | None
    usuario_id: ObjectId
    politica: NomeDaPolitica | None = None


class ServicoDeOperacao:
    """Tudo o que altera uma escala: cadastro, eventos, atracação e mudança de berço."""

    def __init__(
        self,
        escalas: RepositorioDeEscalas,
        bercos: RepositorioDeBercos,
        previsoes: ServicoDePrevisao,
        navios: RepositorioDeNavios,
    ) -> None:
        self._escalas = escalas
        self._bercos = bercos
        self._previsoes = previsoes
        self._navios = navios

    def incluir(
        self, porto_id: str, dados: Documento, usuario_id: ObjectId, agora: datetime
    ) -> Documento:
        """Com a hora da chegada, o navio entra na fila; sem ela, fica entre os esperados."""
        chegou_em = dados.pop("chegou_em", None)
        escala = {"porto_id": porto_id, **dados, "situacao": SituacaoDaEscala.ESPERADA}
        if chegou_em:
            chegou_em = _ao_minuto(chegou_em)
            with _horario_conferido():
                para_linha_do_tempo(escala).conferir(chegou_em, agora)
            escala |= {
                "situacao": SituacaoDaEscala.NA_FILA,
                "chegou_em": chegou_em,
                "registros": [
                    novo_registro(Evento.CHEGADA, chegou_em, agora, usuario_id=usuario_id)
                ],
            }
        incluida = self._escalas.inserir(escala)
        self._cadastrar(dados["navio"], agora)
        return com_andamento(incluida)

    def alterar_antes_de_atracar(
        self, porto_id: str, escala_id: ObjectId, campos: Documento, agora: datetime
    ) -> Documento:
        """Altera ou cancela uma escala que ainda não atracou."""
        escala = self._buscar(porto_id, escala_id)
        if not campos:
            return com_andamento(escala)
        if escala["situacao"] not in (SituacaoDaEscala.ESPERADA, SituacaoDaEscala.NA_FILA):
            raise Conflito("O navio não está mais na fila.")
        alterada = self._gravar(escala, com_mudanca_na_chegada(escala, campos, agora))
        if "navio" in campos:
            self._cadastrar(campos["navio"], agora)
        return alterada

    def _cadastrar(self, navio: Documento, agora: datetime) -> None:
        """Guarda os dados do navio para as próximas viagens dele."""
        if navio.get("imo"):
            self._navios.corrigir(navio, agora)

    def registrar(
        self,
        porto_id: str,
        escala_id: ObjectId,
        pedido: PedidoDeRegistro,
        agora: datetime,
    ) -> Documento:
        """Registra um evento que já aconteceu, na hora em que aconteceu."""
        escala = self._buscar(porto_id, escala_id)
        em = _ao_minuto(pedido.ocorrido_em or agora)
        self._conferir_evento(escala, pedido.evento, em, agora)
        registro = novo_registro(
            pedido.evento, em, agora, usuario_id=pedido.usuario_id, motivo=pedido.motivo
        )
        return self._gravar(escala, _mudancas(escala, pedido.evento, em, pedido.motivo), registro)

    def corrigir(
        self,
        porto_id: str,
        escala_id: ObjectId,
        pedido: PedidoDeCorrecao,
        agora: datetime,
    ) -> Documento:
        """Troca o horário de um evento. O anterior continua no diário da escala."""
        escala = self._buscar(porto_id, escala_id)
        evento = pedido.evento
        em = _ao_minuto(pedido.ocorrido_em)
        with _horario_conferido():
            anterior = para_linha_do_tempo(escala).conferir_correcao(evento, em, agora)
        campos = dict.fromkeys(campos_do_evento(escala, evento), em)
        if evento in (Evento.ATRACACAO, Evento.MUDANCA_DE_BERCO, Evento.DESATRACACAO):
            corrigida = _aplicar(escala, campos)
            for atracacao in [
                *corrigida.get("atracacoes_anteriores", []),
                corrigida.get("atracacao"),
            ]:
                if atracacao is None or atracacao["inicio"] is None:
                    continue
                self._conferir_ocupacao(escala, atracacao)
        registro = novo_registro(
            evento,
            em,
            agora,
            usuario_id=pedido.usuario_id,
            corrige=anterior,
            motivo=pedido.motivo,
        )
        return self._gravar(escala, campos, registro)

    def atracar(
        self,
        porto: Documento,
        escala_id: ObjectId,
        pedido: PedidoDeBerco,
        agora: datetime,
    ) -> Documento:
        documento = self._buscar(porto["_id"], escala_id)
        if documento["situacao"] != SituacaoDaEscala.NA_FILA:
            raise Conflito("O navio não está na fila.")
        escala = para_escala(documento)
        if escala.a_completar:
            raise Conflito("Faltam a capacidade, o comprimento ou o calado do navio.")
        if pendentes := escala.anuencias_pendentes:
            orgaos = tuple(ANUENTES[anuente] for anuente in pendentes)
            raise Conflito(
                "O navio ainda não tem todas as anuências. Faltam: {orgaos}.", orgaos=orgaos
            )
        atracacao = self._ocupar(porto, documento, Evento.ATRACACAO, pedido, agora)
        return self._gravar(
            documento,
            {"situacao": SituacaoDaEscala.ATRACADA, "atracacao": atracacao},
            novo_registro(
                Evento.ATRACACAO,
                atracacao["inicio"],
                agora,
                usuario_id=pedido.usuario_id,
                motivo=pedido.motivo,
            ),
        )

    def mudar_de_berco(
        self,
        porto: Documento,
        escala_id: ObjectId,
        pedido: PedidoDeBerco,
        agora: datetime,
    ) -> Documento:
        """Leva um navio atracado a outro berço, antes ou depois de operar."""
        documento = self._buscar(porto["_id"], escala_id)
        if (documento.get("atracacao") or {}).get("berco_id") == pedido.berco_id:
            raise Conflito("O navio já está neste berço.")
        nova = self._ocupar(porto, documento, Evento.MUDANCA_DE_BERCO, pedido, agora)
        em = nova["inicio"]
        anteriores = documento.get("atracacoes_anteriores", [])
        return self._gravar(
            documento,
            {
                "atracacoes_anteriores": [*anteriores, {**documento["atracacao"], "fim": em}],
                "atracacao": nova,
            },
            novo_registro(
                Evento.MUDANCA_DE_BERCO,
                em,
                agora,
                usuario_id=pedido.usuario_id,
                motivo=pedido.motivo,
            ),
        )

    def _ocupar(
        self,
        porto: Documento,
        documento: Documento,
        evento: Evento,
        pedido: PedidoDeBerco,
        agora: datetime,
    ) -> Documento:
        """Confere se o navio pode entrar no berço e devolve a atracação a gravar."""
        berco = self._bercos.por_id(porto["_id"], pedido.berco_id)
        if berco is None:
            raise NaoEncontrado("Berço não encontrado.")
        if berco["em_manutencao"]:
            raise Conflito("O berço está em manutenção.")
        if ocupante := berco.get("ocupado_por"):
            raise Conflito("O berço está ocupado por {navio}.", navio=ocupante)
        em = _ao_minuto(pedido.ocorrido_em or agora)
        self._conferir_evento(documento, evento, em, agora)
        escala = para_escala(documento)
        if not para_berco(berco).aceita(escala):
            raise DadosInvalidos("O berço não aceita a carga, o comprimento ou o calado do navio.")
        minimo = manobra_minima(escala.navio).praticos
        if pedido.praticos is not None and pedido.praticos < minimo:
            raise DadosInvalidos(
                "O mínimo para este navio é de {minimo} prático(s).", minimo=minimo
            )
        condicoes = CondicoesDoPorto(clima=None, mare=None)
        if agora - em < REGISTRO_TARDIO:
            condicoes = para_condicoes(porto, *self._previsoes.obter(porto, agora))
        if bloqueios := condicoes.bloqueios(escala):
            motivos = tuple(MOTIVOS[bloqueio.fonte] for bloqueio in bloqueios)
            raise Conflito(
                "As condições do porto impedem esta atracação agora: {motivos}.", motivos=motivos
            )
        if evento == Evento.ATRACACAO and not pedido.motivo:
            self._conferir_ordem(porto, escala, para_berco(berco), em, condicoes)
        atracacao = nova_atracacao(
            berco,
            escala.carga.tipo,
            em,
            operador_id=pedido.usuario_id,
            politica=pedido.politica,
            praticos=pedido.praticos,
            rebocadores=pedido.rebocadores,
        )
        self._conferir_ocupacao(documento, atracacao)
        return atracacao

    def _conferir_evento(
        self, escala: Documento, evento: Evento, em: datetime, agora: datetime
    ) -> None:
        linha = para_linha_do_tempo(escala)
        if evento not in linha.proximos(SituacaoDaEscala(escala["situacao"])):
            raise Conflito("Este evento não pode ser registrado na situação atual do navio.")
        with _horario_conferido():
            linha.conferir(em, agora)

    def _conferir_ordem(
        self,
        porto: Documento,
        escala: Escala,
        berco: Berco,
        em: datetime,
        condicoes: CondicoesDoPorto,
    ) -> None:
        politica = POLITICAS[NomeDaPolitica(porto["politica_padrao"])]
        fila = map(para_escala, self._escalas.listar(porto["_id"], SituacaoDaEscala.NA_FILA))
        ja_chegados = [outra for outra in fila if outra.chegou_em <= em]
        if preteridos := politica.preteridos(escala, berco, ja_chegados, condicoes):
            raise Conflito(
                "{navio} está à frente na fila e pode atracar neste berço. "
                "Informe o motivo para atracar fora da ordem.",
                navio=preteridos[0].navio.nome,
            )

    def _conferir_ocupacao(self, escala: Documento, atracacao: Documento) -> None:
        """O índice único só enxerga quem está atracado agora; isto protege o passado."""
        if self._escalas.ha_outro_navio(
            escala["porto_id"],
            atracacao["berco_id"],
            atracacao["inicio"],
            atracacao["fim"],
            escala["_id"],
        ):
            raise Conflito("Outro navio ocupava o berço neste horário.")

    def _gravar(
        self, escala: Documento, campos: Documento, registro: Documento | None = None
    ) -> Documento:
        try:
            alterada = self._escalas.alterar(escala, campos, [registro] if registro else [])
        except DuplicateKeyError as erro:
            raise Conflito("O berço já está ocupado.") from erro
        if alterada is None:
            raise Conflito("O navio mudou enquanto você registrava. Atualize a tela.")
        return com_andamento(alterada)

    def _buscar(self, porto_id: str, escala_id: ObjectId) -> Documento:
        escala = self._escalas.por_id(porto_id, escala_id)
        if escala is None:
            raise NaoEncontrado("Escala não encontrada.")
        return escala


def _ao_minuto(em: datetime) -> datetime:
    """A tela informa hora e minuto; segundos fariam um evento parecer anterior ao outro."""
    return em.astimezone(UTC).replace(second=0, microsecond=0)


def _mudancas(escala: Documento, evento: Evento, em: datetime, motivo: str | None) -> Documento:
    """Os campos que o registro de um evento altera na escala."""
    paradas = (escala.get("atracacao") or {}).get("paradas", [])
    match evento:
        case Evento.CHEGADA:
            return {"chegou_em": em, "situacao": SituacaoDaEscala.NA_FILA}
        case Evento.PERDA_DA_VEZ:
            return {"na_fila_desde": em}
        case Evento.INICIO_DA_OPERACAO:
            return {"atracacao.operacao_inicio": em}
        case Evento.PARADA:
            return {"atracacao.paradas": [*paradas, {"motivo": motivo, "inicio": em, "fim": None}]}
        case Evento.RETOMADA:
            return {f"atracacao.paradas.{len(paradas) - 1}.fim": em}
        case Evento.FIM_DA_OPERACAO:
            return {"atracacao.operacao_fim": em}
        case Evento.DESATRACACAO:
            return {"atracacao.fim": em, "situacao": SituacaoDaEscala.CONCLUIDA}
        case _:
            raise ValueError(f"{evento} depende do berço e tem método próprio")


def _aplicar(documento: Documento, campos: Documento) -> Documento:
    """Cópia do documento com os campos trocados, como o `$set` do MongoDB faria."""
    copia = deepcopy(documento)
    for caminho, valor in campos.items():
        *pais, ultimo = caminho.split(".")
        alvo: Any = copia
        for parte in pais:
            alvo = alvo[int(parte) if isinstance(alvo, list) else parte]
        alvo[ultimo] = valor
    return copia


@contextmanager
def _horario_conferido() -> Iterator[None]:
    try:
        yield
    except HorarioInvalido as erro:
        raise DadosInvalidos(str(erro)) from erro
