from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from pymongo.errors import DuplicateKeyError

from app.banco import Documento
from app.dominio.berco import Berco
from app.dominio.escala import Anuente, Escala, SituacaoDaEscala
from app.dominio.manobra import manobra_minima
from app.dominio.movimentacao import Evento, HorarioInvalido
from app.dominio.plano import Ocupacao, planejar
from app.dominio.politicas import POLITICAS, NomeDaPolitica
from app.dominio.risco import CondicoesDoPorto, Fonte
from app.repositorios.bercos import RepositorioDeBercos
from app.repositorios.escalas import FiltroDoHistorico, RepositorioDeEscalas
from app.repositorios.navios import RepositorioDeNavios
from app.servicos.conversao import (
    campos_do_evento,
    com_andamento,
    com_ocupantes,
    para_berco,
    para_condicoes,
    para_escala,
    para_linha_do_tempo,
    para_operacoes,
)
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


class ServicoDeOperacao:
    """Fila, atracações e painel de um porto."""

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

    def listar(
        self, porto_id: str, situacao: SituacaoDaEscala, pular: int, limite: int
    ) -> list[Documento]:
        return _com_andamento(self._escalas.listar(porto_id, situacao, pular, limite))

    def historico(
        self, porto_id: str, filtro: FiltroDoHistorico, pular: int, limite: int
    ) -> dict[str, Any]:
        escalas, total = self._escalas.historico(porto_id, filtro, pular, limite)
        return {"total": total, "escalas": _com_andamento(escalas)}

    def opcoes_do_historico(self, porto_id: str) -> dict[str, Any]:
        return {
            "navios": self._escalas.navios_do_historico(porto_id),
            "bercos": self._bercos.listar(porto_id),
        }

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
                "registros": [_registro(Evento.CHEGADA, chegou_em, usuario_id, agora)],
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
        alterada = self._gravar(escala, campos)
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
        evento: Evento,
        ocorrido_em: datetime | None,
        motivo: str | None,
        usuario_id: ObjectId,
        agora: datetime,
    ) -> Documento:
        """Registra um evento que já aconteceu, na hora em que aconteceu."""
        escala = self._buscar(porto_id, escala_id)
        em = _ao_minuto(ocorrido_em or agora)
        self._conferir_evento(escala, evento, em, agora)
        registro = _registro(evento, em, usuario_id, agora, motivo=motivo)
        return self._gravar(escala, _mudancas(escala, evento, em, motivo), registro)

    def corrigir(
        self,
        porto_id: str,
        escala_id: ObjectId,
        evento: Evento,
        ocorrido_em: datetime,
        motivo: str,
        usuario_id: ObjectId,
        agora: datetime,
    ) -> Documento:
        """Troca o horário de um evento. O anterior continua no diário da escala."""
        escala = self._buscar(porto_id, escala_id)
        em = _ao_minuto(ocorrido_em)
        with _horario_conferido():
            anterior = para_linha_do_tempo(escala).conferir_correcao(evento, em, agora)
        campos = dict.fromkeys(campos_do_evento(escala, evento), em)
        if evento in (Evento.ATRACACAO, Evento.MUDANCA_DE_BERCO, Evento.DESATRACACAO):
            corrigida = _aplicar(escala, campos)
            for atracacao in [*corrigida.get("atracacoes_anteriores", []), corrigida["atracacao"]]:
                self._conferir_ocupacao(escala_id, atracacao)
        registro = _registro(evento, em, usuario_id, agora, corrige=anterior, motivo=motivo)
        return self._gravar(escala, campos, registro)

    def atracar(
        self,
        porto: Documento,
        escala_id: ObjectId,
        pedido: Documento,
        operador_id: ObjectId,
        agora: datetime,
    ) -> Documento:
        documento = self._buscar(porto["_id"], escala_id)
        if documento["situacao"] != SituacaoDaEscala.NA_FILA:
            raise Conflito("O navio não está na fila.")
        escala = para_escala(documento)
        if escala.a_completar:
            raise Conflito("Falta informar a capacidade do navio.")
        if pendentes := escala.anuencias_pendentes:
            orgaos = ", ".join(ANUENTES[anuente] for anuente in pendentes)
            raise Conflito(f"O navio ainda não tem todas as anuências. Faltam: {orgaos}.")
        em = _ao_minuto(pedido["ocorrido_em"] or agora)
        atracacao = self._ocupar(porto, documento, Evento.ATRACACAO, pedido, em, operador_id, agora)
        return self._gravar(
            documento,
            {"situacao": SituacaoDaEscala.ATRACADA, "atracacao": atracacao},
            _registro(Evento.ATRACACAO, em, operador_id, agora, motivo=pedido["motivo"]),
        )

    def mudar_de_berco(
        self,
        porto: Documento,
        escala_id: ObjectId,
        pedido: Documento,
        operador_id: ObjectId,
        agora: datetime,
    ) -> Documento:
        """Leva um navio atracado a outro berço, antes ou depois de operar."""
        documento = self._buscar(porto["_id"], escala_id)
        if (documento.get("atracacao") or {}).get("berco_id") == pedido["berco_id"]:
            raise Conflito("O navio já está neste berço.")
        em = _ao_minuto(pedido["ocorrido_em"] or agora)
        nova = self._ocupar(
            porto, documento, Evento.MUDANCA_DE_BERCO, pedido, em, operador_id, agora
        )
        anteriores = documento.get("atracacoes_anteriores", [])
        return self._gravar(
            documento,
            {
                "atracacoes_anteriores": [*anteriores, {**documento["atracacao"], "fim": em}],
                "atracacao": nova,
            },
            _registro(Evento.MUDANCA_DE_BERCO, em, operador_id, agora, motivo=pedido["motivo"]),
        )

    def _ocupar(
        self,
        porto: Documento,
        documento: Documento,
        evento: Evento,
        pedido: Documento,
        em: datetime,
        operador_id: ObjectId,
        agora: datetime,
    ) -> Documento:
        """Confere se o navio pode entrar no berço e devolve a atracação a gravar."""
        berco = self._bercos.por_id(porto["_id"], pedido["berco_id"])
        if berco is None:
            raise NaoEncontrado("Berço não encontrado.")
        if berco["em_manutencao"]:
            raise Conflito("O berço está em manutenção.")
        self._conferir_evento(documento, evento, em, agora)
        escala = para_escala(documento)
        if not para_berco(berco).aceita(escala):
            raise DadosInvalidos("O berço não aceita a carga, o comprimento ou o calado do navio.")
        minimo = manobra_minima(escala.navio).praticos
        if pedido["praticos"] is not None and pedido["praticos"] < minimo:
            raise DadosInvalidos(f"O mínimo para este navio é de {minimo} prático(s).")
        condicoes = CondicoesDoPorto(clima=None, mare=None)
        if agora - em < REGISTRO_TARDIO:
            condicoes = self._condicoes(porto, agora)
        if bloqueios := condicoes.bloqueios(escala):
            motivos = " e ".join(MOTIVOS[bloqueio.fonte] for bloqueio in bloqueios)
            raise Conflito(f"As condições do porto impedem esta atracação agora: {motivos}.")
        if evento == Evento.ATRACACAO and not pedido["motivo"]:
            self._conferir_ordem(porto, escala, para_berco(berco), em, condicoes)
        atracacao = {
            "berco_id": berco["_id"],
            "berco_identificador": berco["identificador"],
            "inicio": em,
            "operacao_inicio": None,
            "operacao_fim": None,
            "fim": None,
            "operador_id": operador_id,
            "politica": pedido.get("politica"),
            "paradas": [],
            # Copiada para que uma mudança no cadastro não altere o histórico
            "prancha_minima": berco.get("pranchas_minimas", {}).get(escala.carga.tipo),
            "praticos": pedido["praticos"],
            "rebocadores": pedido["rebocadores"],
        }
        self._conferir_ocupacao(documento["_id"], atracacao)
        return atracacao

    def plano(self, porto: Documento, agora: datetime) -> dict[str, Any]:
        """Previsão de uso dos berços: quem está atracado, a fila e os navios esperados."""
        porto_id = porto["_id"]
        atracadas = self._escalas.atracadas_por_berco(porto_id)
        documentos = self._bercos.listar(porto_id)
        bercos = {berco.id: berco for berco in _para_bercos(documentos, atracadas)}
        ocupadas = [
            Ocupacao(
                escala=para_escala(documento),
                berco=bercos[str(berco_id)],
                inicio=documento["atracacao"]["inicio"],
                fim=_saida_prevista(documento, agora),
            )
            for berco_id, documento in atracadas.items()
        ]
        politica = POLITICAS[NomeDaPolitica(porto["politica_padrao"])]
        fila = map(para_escala, self._escalas.listar(porto_id, SituacaoDaEscala.NA_FILA))
        esperadas = map(para_escala, self._escalas.listar(porto_id, SituacaoDaEscala.ESPERADA))
        plano = planejar(
            [*politica.ordenar(fila), *esperadas],
            list(bercos.values()),
            {ocupacao.berco.id: ocupacao.fim for ocupacao in ocupadas},
            agora,
        )
        ocupacoes = ocupadas + plano.ocupacoes
        return {
            "calculado_em": agora,
            "bercos": [
                {
                    "id": berco.id,
                    "identificador": berco.identificador,
                    "em_manutencao": berco.em_manutencao,
                    "ocupacoes": [
                        {
                            "escala_id": ocupacao.escala.id,
                            "navio": ocupacao.escala.navio.nome,
                            "inicio": ocupacao.inicio,
                            "fim": ocupacao.fim,
                            "atracado": ocupacao in ocupadas,
                        }
                        for ocupacao in ocupacoes
                        if ocupacao.berco.id == berco.id
                    ],
                }
                for berco in bercos.values()
            ],
            "sem_berco": [escala.navio.nome for escala in plano.sem_berco],
        }

    def fila(self, porto: Documento, politica: NomeDaPolitica, agora: datetime) -> list[Documento]:
        """Fila na ordem da política, com o risco e o tempo estimado de cada navio."""
        porto_id = porto["_id"]
        fila = self._escalas.listar(porto_id, SituacaoDaEscala.NA_FILA)
        atracadas = self._escalas.atracadas_por_berco(porto_id)
        bercos = _para_bercos(self._bercos.listar(porto_id), atracadas)
        return _ordenar(fila, politica, self._condicoes(porto, agora), bercos)

    def painel(self, porto: Documento, agora: datetime) -> dict[str, Any]:
        porto_id = porto["_id"]
        politica = NomeDaPolitica(porto["politica_padrao"])
        fila = self._escalas.listar(porto_id, SituacaoDaEscala.NA_FILA)
        atracadas = self._escalas.atracadas_por_berco(porto_id)
        bercos = self._bercos.listar(porto_id)
        bercos_do_dominio = _para_bercos(bercos, atracadas)
        clima, mare = self._previsoes.obter(porto, agora)
        condicoes = para_condicoes(porto, clima, mare)
        sugestao = POLITICAS[politica].sugerir(
            [para_escala(escala) for escala in fila],
            bercos_do_dominio,
            condicoes,
        )
        return {
            "porto": porto,
            "clima": condicoes.clima
            and {
                "vento_ms": condicoes.clima.vento_ms,
                "chuva_mm": condicoes.clima.chuva_mm,
                "cargas_paradas": condicoes.clima.cargas_paradas,
                "nivel": condicoes.clima.nivel.name,
                "obtido_em": clima["obtido_em"],
            },
            "mare": condicoes.mare
            and {
                "altura_m": condicoes.mare.altura_m,
                "profundidade_disponivel_m": condicoes.mare.profundidade_disponivel_m,
                "calado_maximo_m": condicoes.mare.calado_maximo_m,
                "nivel": condicoes.mare.nivel.name,
                "obtido_em": mare["obtido_em"],
            },
            "fila": _ordenar(fila, politica, condicoes, bercos_do_dominio),
            "esperadas": _com_andamento(self._escalas.listar(porto_id, SituacaoDaEscala.ESPERADA)),
            "bercos": com_ocupantes(bercos, atracadas),
            "sugestao": sugestao
            and {
                "escala_id": sugestao[0].id,
                "navio": sugestao[0].navio.nome,
                "berco_id": sugestao[1].id,
                "berco": sugestao[1].identificador,
                "politica": politica,
            },
        }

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
                f"{preteridos[0].navio.nome} está à frente na fila e pode atracar neste berço. "
                "Informe o motivo para atracar fora da ordem."
            )

    def _conferir_ocupacao(self, escala_id: ObjectId, atracacao: Documento) -> None:
        """O índice único só enxerga quem está atracado agora; isto protege o passado."""
        if self._escalas.ha_outro_navio(
            atracacao["berco_id"], atracacao["inicio"], atracacao["fim"], escala_id
        ):
            raise Conflito("Outro navio ocupava o berço neste horário.")

    def _gravar(
        self, escala: Documento, campos: Documento, registro: Documento | None = None
    ) -> Documento:
        try:
            alterada = self._escalas.alterar(escala, campos, registro)
        except DuplicateKeyError as erro:
            raise Conflito("O berço já está ocupado.") from erro
        if alterada is None:
            raise Conflito("O navio mudou enquanto você registrava. Atualize a tela.")
        return com_andamento(alterada)

    def _condicoes(self, porto: Documento, agora: datetime) -> CondicoesDoPorto:
        return para_condicoes(porto, *self._previsoes.obter(porto, agora))

    def _buscar(self, porto_id: str, escala_id: ObjectId) -> Documento:
        escala = self._escalas.por_id(porto_id, escala_id)
        if escala is None:
            raise NaoEncontrado("Escala não encontrada.")
        return escala


def _com_andamento(escalas: list[Documento]) -> list[Documento]:
    return [com_andamento(escala) for escala in escalas]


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


def _saida_prevista(escala: Documento, agora: datetime) -> datetime:
    """Desconta do tempo estimado o que já foi trabalhado."""
    if escala["atracacao"].get("operacao_fim"):
        return agora
    trabalhadas = sum(operacao.horas(agora) for operacao in para_operacoes(escala))
    return agora + timedelta(hours=max(para_escala(escala).tempo_estimado_h - trabalhadas, 0))


def _registro(
    evento: Evento,
    ocorrido_em: datetime,
    usuario_id: ObjectId,
    agora: datetime,
    *,
    corrige: datetime | None = None,
    motivo: str | None = None,
) -> Documento:
    return {
        "evento": evento,
        "ocorrido_em": ocorrido_em,
        "registrado_em": agora,
        "usuario_id": usuario_id,
        "corrige": corrige,
        "motivo": motivo,
    }


@contextmanager
def _horario_conferido() -> Iterator[None]:
    try:
        yield
    except HorarioInvalido as erro:
        raise DadosInvalidos(str(erro)) from erro


def _para_bercos(bercos: list[Documento], atracadas: Mapping[ObjectId, Documento]) -> list[Berco]:
    return [para_berco(berco, ocupado=berco["_id"] in atracadas) for berco in bercos]


def _ordenar(
    fila: list[Documento],
    politica: NomeDaPolitica,
    condicoes: CondicoesDoPorto,
    bercos: list[Berco],
) -> list[Documento]:
    documentos = {str(escala["_id"]): escala for escala in fila}
    escalas = [para_escala(escala) for escala in fila]
    regra = POLITICAS[politica]
    return [
        {
            **com_andamento(documentos[escala.id]),
            "risco": condicoes.status(escala),
            "bloqueios": [evento.fonte for evento in condicoes.bloqueios(escala)],
            "cabe_no_porto": any(berco.comporta(escala) for berco in bercos),
            "bercos_livres": [berco.id for berco in bercos if berco.aceita(escala)],
            "anuencias_pendentes": escala.anuencias_pendentes,
            "exige_motivo_em": [
                berco.id
                for berco in bercos
                if berco.aceita(escala) and regra.preteridos(escala, berco, escalas, condicoes)
            ],
            "tempo_estimado_h": escala.tempo_estimado_h,
        }
        for escala in regra.ordenar(escalas)
    ]
