"""Decide o que a lista do porto muda em uma escala. Não grava nada.

O navio só avança: a lista nunca desfaz um evento que alguém registrou aqui.
"""

from dataclasses import dataclass, field
from datetime import datetime

from app.banco import Documento
from app.dominio.anuncio import Anuncio
from app.dominio.escala import SituacaoDaEscala, TipoDeAtracacao
from app.dominio.movimentacao import Evento
from app.servicos.conversao import dados_da_viagem
from app.servicos.documentos import nova_atracacao, novo_registro

ETAPAS = (
    SituacaoDaEscala.ESPERADA,
    SituacaoDaEscala.NA_FILA,
    SituacaoDaEscala.ATRACADA,
    SituacaoDaEscala.CONCLUIDA,
)
DO_CADASTRO = ("nome", "comprimento_m", "capacidade", "boca_m", "arqueacao_bruta")


@dataclass(slots=True)
class Mudanca:
    agora: datetime
    campos: Documento = field(default_factory=dict)
    registros: list[Documento] = field(default_factory=list)
    remover: list[str] = field(default_factory=list)

    def registrar(
        self, evento: Evento, em: datetime | None, corrige: datetime | None = None
    ) -> None:
        """Guarda no diário da escala o que o porto informou. Sem a hora, não há o que registrar."""
        if em is None:
            return
        self.registros.append(novo_registro(evento, em, self.agora, corrige=corrige))


def dados_do_navio(anuncio: Anuncio) -> Documento:
    return {campo: getattr(anuncio, campo, None) for campo in DO_CADASTRO}


def nova_escala(
    porto_id: str,
    anuncio: Anuncio,
    navio: Documento,
    berco: Documento | None,
    agora: datetime,
) -> Documento:
    nova: Documento = {
        "porto_id": porto_id,
        "navio": {"imo": anuncio.imo, **{campo: navio.get(campo) for campo in DO_CADASTRO}},
        "calado_m": anuncio.calado_m,
        "carga": {
            "tipo": anuncio.tipo_carga,
            "volume": anuncio.volume,
            "origem": "",
            "destino": "",
        },
        "tipo_de_atracacao": TipoDeAtracacao.SEQUENCIAL,
        "anuencias": [],
        "situacao": SituacaoDaEscala.ESPERADA,
        "importacao": _importacao(None, anuncio, agora),
    }
    if anuncio.chegada_prevista:
        nova["chegada_prevista"] = anuncio.chegada_prevista
    mudanca = _avanco(nova, anuncio, berco, agora)
    return {**nova, **mudanca.campos, "registros": mudanca.registros}


def mudanca_da_escala(
    escala: Documento,
    anuncio: Anuncio,
    navio: Documento,
    berco: Documento | None,
    agora: datetime,
) -> Mudanca | None:
    """O que a lista muda na escala, ou None se a escala já está à frente dela."""
    if escala["situacao"] == SituacaoDaEscala.CANCELADA:
        return None
    if _saiu_por_engano(escala, anuncio):
        campos: Documento = {"situacao": SituacaoDaEscala.ATRACADA}
        return Mudanca(agora, {**campos, "importacao": _importacao(escala, anuncio, agora)})
    mudanca = _avanco(escala, anuncio, berco, agora)
    situacao = mudanca.campos.get("situacao", escala["situacao"])
    if situacao != anuncio.situacao:
        return None
    campos = _dados_do_porto(escala, anuncio, navio)
    mudanca.campos = {**campos, **mudanca.campos, "importacao": _importacao(escala, anuncio, agora)}
    return mudanca


def _saiu_por_engano(escala: Documento, anuncio: Anuncio) -> bool:
    """O navio sumiu de uma leitura dos atracados e voltou na seguinte, no mesmo berço."""
    return (
        escala["situacao"] == SituacaoDaEscala.CONCLUIDA
        and anuncio.situacao == SituacaoDaEscala.ATRACADA
        and escala["atracacao"]["fim"] is None
        and escala.get("importacao", {}).get("recebido", {}).get("berco") == anuncio.berco
    )


def _avanco(
    escala: Documento, anuncio: Anuncio, berco: Documento | None, agora: datetime
) -> Mudanca:
    """Leva a escala à situação do anúncio, com os horários que o porto informou."""
    mudanca = Mudanca(agora)
    atual, nova = escala["situacao"], anuncio.situacao
    recebido = escala.get("importacao", {}).get("recebido", {})
    if nova != SituacaoDaEscala.ESPERADA:
        _informar_chegada(mudanca, escala, anuncio, recebido)
    if atual == nova == SituacaoDaEscala.ATRACADA:
        _acompanhar_no_berco(mudanca, escala, anuncio, berco, recebido)
    elif atual == nova == SituacaoDaEscala.CONCLUIDA:
        if anuncio.saiu_em and escala["atracacao"]["fim"] is None:
            mudanca.campos["atracacao.fim"] = anuncio.saiu_em
            mudanca.registrar(Evento.DESATRACACAO, anuncio.saiu_em)
    elif nova == SituacaoDaEscala.NA_FILA and atual == SituacaoDaEscala.ATRACADA:
        # Só se era o porto que o mostrava atracado, e não um operador
        if recebido.get("situacao") == atual:
            _voltar_a_fundear(mudanca, escala, anuncio)
    elif ETAPAS.index(nova) > ETAPAS.index(atual):
        if nova == SituacaoDaEscala.NA_FILA:
            _entrar_na_fila(mudanca, anuncio, berco)
        elif berco:
            _ocupar_berco(mudanca, escala, anuncio, berco)
    return mudanca


def _informar_chegada(
    mudanca: Mudanca, escala: Documento, anuncio: Anuncio, recebido: Documento
) -> None:
    atual = escala.get("chegou_em")
    # A hora que o operador registrou prevalece
    if anuncio.chegou_em in (None, atual) or atual not in (None, recebido.get("chegou_em")):
        return
    mudanca.campos["chegou_em"] = anuncio.chegou_em
    mudanca.registrar(Evento.CHEGADA, anuncio.chegou_em, atual)


def _entrar_na_fila(mudanca: Mudanca, anuncio: Anuncio, berco: Documento | None) -> None:
    mudanca.campos["situacao"] = SituacaoDaEscala.NA_FILA
    if anuncio.saiu_em and berco:  # já operou uma parte e espera para atracar de novo
        passagem = {
            **nova_atracacao(berco, anuncio.tipo_carga, anuncio.atracou_em),
            "fim": anuncio.saiu_em,
        }
        mudanca.campos["atracacoes_anteriores"] = [passagem]
        mudanca.registrar(Evento.ATRACACAO, anuncio.atracou_em)
        mudanca.registrar(Evento.DESATRACACAO, anuncio.saiu_em)


def _voltar_a_fundear(mudanca: Mudanca, escala: Documento, anuncio: Anuncio) -> None:
    saida = {**escala["atracacao"], "fim": anuncio.saiu_em}
    mudanca.campos |= {
        "situacao": SituacaoDaEscala.NA_FILA,
        "atracacoes_anteriores": [*escala.get("atracacoes_anteriores", []), saida],
    }
    mudanca.remover.append("atracacao")
    mudanca.registrar(Evento.DESATRACACAO, anuncio.saiu_em)


def _ocupar_berco(mudanca: Mudanca, escala: Documento, anuncio: Anuncio, berco: Documento) -> None:
    """Também serve a quem já saiu, que passou pelo berço entre uma leitura e outra."""
    atracacao = escala.get("atracacao")
    if atracacao is None:
        atracacao = nova_atracacao(berco, anuncio.tipo_carga, anuncio.atracou_em)
        mudanca.registrar(Evento.ATRACACAO, anuncio.atracou_em)
    if anuncio.situacao == SituacaoDaEscala.CONCLUIDA:
        atracacao = {**atracacao, "fim": anuncio.saiu_em}
        mudanca.registrar(Evento.DESATRACACAO, anuncio.saiu_em)
    mudanca.campos |= {"situacao": anuncio.situacao, "atracacao": atracacao}


def _acompanhar_no_berco(
    mudanca: Mudanca,
    escala: Documento,
    anuncio: Anuncio,
    berco: Documento | None,
    recebido: Documento,
) -> None:
    """Segue o porto se ele mostra o navio em outro berço ou informa outra hora de atracação."""
    atracacao = escala["atracacao"]
    inicio, informado = atracacao["inicio"], anuncio.atracou_em
    outro_berco = recebido.get("berco") not in (None, anuncio.berco)
    if berco and outro_berco and atracacao["berco_id"] != berco["_id"]:
        # Sem uma hora nova, o porto só mostrou o navio em outro berço
        em = informado if informado != inicio else None
        mudanca.campos |= {
            "atracacoes_anteriores": [
                *escala.get("atracacoes_anteriores", []),
                {**atracacao, "fim": em},
            ],
            "atracacao": nova_atracacao(berco, anuncio.tipo_carga, em),
        }
        mudanca.registrar(Evento.MUDANCA_DE_BERCO, em)
    elif informado not in (None, inicio) and inicio in (None, recebido.get("atracou_em")):
        mudanca.campos["atracacao.inicio"] = informado
        mudanca.registrar(Evento.ATRACACAO, informado, inicio)


def _dados_do_porto(escala: Documento, anuncio: Anuncio, navio: Documento) -> Documento:
    """Segue o porto só nos dados que ainda são os que ele tinha informado antes."""
    atual = dados_da_viagem(escala)
    anterior = escala.get("importacao", {}).get("recebido", {})
    campos: Documento = {}
    for campo, valor in _novidades(anuncio).items():
        falta = atual[campo] is None and campo != "chegada_prevista"
        if falta or (campo in anterior and atual[campo] == anterior[campo]):
            campos[campo] = {**escala["carga"], **valor} if campo == "carga" else valor
    for campo in DO_CADASTRO:
        if escala["navio"].get(campo) is None and navio.get(campo) is not None:
            campos[f"navio.{campo}"] = navio[campo]
    if escala["navio"].get("imo") is None and anuncio.imo:
        campos["navio.imo"] = anuncio.imo
    return campos


def _viagem(anuncio: Anuncio) -> Documento:
    """O que o operador também pode alterar, sem o que o porto não informou."""
    dados = {
        "chegada_prevista": anuncio.chegada_prevista,
        "calado_m": anuncio.calado_m,
        "carga": {"tipo": anuncio.tipo_carga, "volume": anuncio.volume},
    }
    return {campo: valor for campo, valor in dados.items() if valor is not None}


def _novidades(anuncio: Anuncio) -> Documento:
    """Os dados que atualizam uma escala já importada."""
    dados = _viagem(anuncio)
    # No berço, a lista de Santos traz só o que se opera ali, e não a carga da viagem toda
    if anuncio.situacao in (SituacaoDaEscala.ATRACADA, SituacaoDaEscala.CONCLUIDA):
        del dados["carga"]
    return dados


def _importacao(escala: Documento | None, anuncio: Anuncio, agora: datetime) -> Documento:
    anterior = (escala or {}).get("importacao", {})
    onde = {
        "situacao": anuncio.situacao,
        "berco": anuncio.berco,
        "chegou_em": anuncio.chegou_em,
        "atracou_em": anuncio.atracou_em,
    }
    chaves = dict.fromkeys([*anterior.get("chaves", []), *anuncio.chaves])
    return {
        # O navio publicado sem o número da viagem ganha um, que não se repete em outra visita
        "chaves": list(chaves) or [f"{anuncio.nome}/{agora:%Y-%m-%dT%H:%M}"],
        "recebido": {
            **_viagem(anuncio),
            **anterior.get("recebido", {}),
            **_novidades(anuncio),
            **{campo: valor for campo, valor in onde.items() if valor is not None},
        },
        "mercadorias": anuncio.mercadorias,
        "visto_desde": anterior.get("visto_desde", agora),
        "visto_em": agora,
    }
