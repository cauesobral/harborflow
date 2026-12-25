"""Conversão dos documentos do MongoDB para o domínio."""

from collections.abc import Mapping
from dataclasses import asdict
from datetime import UTC, datetime

from bson import ObjectId

from app.banco import Documento
from app.dominio.alertas import PrevisaoAnterior, previsao_anterior
from app.dominio.anuncio import ESTIMAM_CONTEINERES
from app.dominio.berco import Berco
from app.dominio.escala import (
    Anuente,
    Carga,
    Escala,
    Navio,
    SituacaoDaEscala,
    TipoCarga,
    TipoDeAtracacao,
    atraso_da_chegada_h,
)
from app.dominio.manobra import manobra_minima
from app.dominio.movimentacao import Evento, LinhaDoTempo, Marco
from app.dominio.operacao import (
    MotivoDaParada,
    Operacao,
    Parada,
    Produtividade,
    produtividade,
)
from app.dominio.risco import CondicaoClimatica, CondicoesDoPorto, JanelaDeMare, LimitesDeAlerta


def chegada_informada(documento: Documento) -> datetime | None:
    """A hora da chegada, ou None se ninguém a informou.

    Os dados abertos repetem a da atracação quando o porto não registrou a chegada, como em
    Paranaguá. Ela só serve para situar o navio no tempo: não quer dizer que ele não esperou.
    """
    chegou_em: datetime | None = documento.get("chegou_em")
    if documento.get("importacao", {}).get("historico"):
        _, primeira = _atracacoes(documento)[0]
        if chegou_em == primeira["inicio"]:
            return None
    return chegou_em


def para_escala(documento: Documento) -> Escala:
    carga = documento["carga"]
    # Sem a hora da chegada, a ordem segue a data mais próxima que se conhece
    chegada = (
        documento.get("chegou_em")
        or documento.get("chegada_prevista")
        or (documento.get("atracacao") or {}).get("inicio")
        or documento.get("importacao", {}).get("visto_desde")
    )
    return Escala(
        navio=Navio(**documento["navio"]),
        carga=Carga(**{**carga, "tipo": carga["tipo"] and TipoCarga(carga["tipo"])}),
        calado_m=documento["calado_m"],
        chegou_em=chegada,
        chegada_conhecida=chegada_informada(documento) is not None
        or documento["situacao"] == SituacaoDaEscala.ESPERADA,
        na_fila_desde=documento.get("na_fila_desde"),
        tipo_de_atracacao=TipoDeAtracacao(
            documento.get("tipo_de_atracacao", TipoDeAtracacao.SEQUENCIAL)
        ),
        anuencias=_anuencias(documento),
        id=str(documento["_id"]),
    )


def _anuencias(documento: Documento) -> frozenset[Anuente]:
    """Os navios anteriores ao controle de anuências não têm o campo e contam como liberados."""
    return frozenset(Anuente(anuente) for anuente in documento.get("anuencias", Anuente))


def _atracacoes(documento: Documento) -> list[tuple[str, Documento]]:
    """As atracações da escala, da primeira à atual, com o caminho de cada uma no documento."""
    anteriores = documento.get("atracacoes_anteriores", [])
    atracacoes = [(f"atracacoes_anteriores.{i}", item) for i, item in enumerate(anteriores)]
    if atual := documento.get("atracacao"):
        atracacoes.append(("atracacao", atual))
    return atracacoes


def _horarios(documento: Documento) -> list[tuple[Marco, tuple[str, ...]]]:
    """Os eventos da escala, em ordem, e os campos em que o horário de cada um está gravado."""
    horarios: list[tuple[Evento, datetime | None, tuple[str, ...]]] = [
        (Evento.CHEGADA, chegada_informada(documento), ("chegou_em",)),
        (Evento.PERDA_DA_VEZ, documento.get("na_fila_desde"), ("na_fila_desde",)),
    ]
    saida_anterior: tuple[str, ...] = ()
    saiu_em = None
    for caminho, atracacao in _atracacoes(documento):
        entrada = Evento.ATRACACAO
        campos: tuple[str, ...] = (f"{caminho}.inicio",)
        if saida_anterior and saiu_em == atracacao["inicio"]:
            # Na mudança, a hora de sair de um berço é a de entrar no outro
            entrada, campos = Evento.MUDANCA_DE_BERCO, (*campos, *saida_anterior)
        elif saida_anterior:  # voltou a fundear entre um berço e o outro
            horarios.append((Evento.DESATRACACAO, saiu_em, saida_anterior))
        horarios.append((entrada, atracacao["inicio"], campos))
        saida_anterior, saiu_em = (f"{caminho}.fim",), atracacao["fim"]
        inicio, fim = (f"{caminho}.{campo}" for campo in ("operacao_inicio", "operacao_fim"))
        horarios.append((Evento.INICIO_DA_OPERACAO, atracacao.get("operacao_inicio"), (inicio,)))
        for i, parada in enumerate(atracacao.get("paradas", [])):
            campo = f"{caminho}.paradas.{i}"
            horarios.append((Evento.PARADA, parada["inicio"], (f"{campo}.inicio",)))
            horarios.append((Evento.RETOMADA, parada["fim"], (f"{campo}.fim",)))
        horarios.append((Evento.FIM_DA_OPERACAO, atracacao.get("operacao_fim"), (fim,)))
    if saida_anterior:
        horarios.append((Evento.DESATRACACAO, saiu_em, saida_anterior))
    return [(Marco(evento, em), campos) for evento, em, campos in horarios if em is not None]


def para_linha_do_tempo(documento: Documento) -> LinhaDoTempo:
    return LinhaDoTempo([marco for marco, _ in _horarios(documento)])


def campos_do_evento(documento: Documento, evento: Evento) -> tuple[str, ...]:
    """Onde está gravado o horário da última ocorrência de um evento já registrado."""
    return next(c for marco, c in reversed(_horarios(documento)) if marco.evento == evento)


def para_operacoes(documento: Documento) -> list[Operacao]:
    return [
        Operacao(
            inicio=atracacao["operacao_inicio"],
            fim=atracacao.get("operacao_fim"),
            paradas=[
                Parada(MotivoDaParada(parada["motivo"]), parada["inicio"], parada["fim"])
                for parada in atracacao.get("paradas", [])
            ],
        )
        for _, atracacao in _atracacoes(documento)
        if atracacao.get("operacao_inicio")
    ]


def dados_da_viagem(documento: Documento) -> Documento:
    """O que o porto também informa na lista de navios esperados, no mesmo formato."""
    carga = documento["carga"]
    return {
        "chegada_prevista": documento.get("chegada_prevista"),
        "calado_m": documento["calado_m"],
        "carga": {"tipo": carga["tipo"], "volume": carga["volume"]},
    }


def diferencas_do_anuncio(documento: Documento) -> Documento:
    """O que o porto informa de diferente da escala, enquanto o navio não chega."""
    if "importacao" not in documento or documento["situacao"] != SituacaoDaEscala.ESPERADA:
        return {}
    atual = dados_da_viagem(documento)
    recebido = documento["importacao"]["recebido"]
    return {
        campo: recebido[campo]
        for campo, valor in atual.items()
        if recebido.get(campo, valor) != valor
    }


def volume_estimado(documento: Documento) -> bool:
    """Se a quantidade da carga é a calculada na importação, e não uma informada por alguém."""
    carga = dados_da_viagem(documento)["carga"]
    return (
        documento["porto_id"] in ESTIMAM_CONTEINERES
        and carga["tipo"] == TipoCarga.CONTEINERES
        and documento.get("importacao", {}).get("recebido", {}).get("carga") == carga
    )


def _diferencas(documento: Documento) -> Documento:
    diferencas = diferencas_do_anuncio(documento)
    if carga := diferencas.get("carga"):
        estimado = (
            documento["porto_id"] in ESTIMAM_CONTEINERES and carga["tipo"] == TipoCarga.CONTEINERES
        )
        return {**diferencas, "carga": {**carga, "volume_estimado": estimado}}
    return diferencas


def com_andamento(documento: Documento) -> Documento:
    """Acrescenta à escala o que pode ser registrado em seguida e o que já dá para medir."""
    linha = para_linha_do_tempo(documento)
    importacao = documento.get("importacao", {})
    do_historico = importacao.get("historico", False)
    return {
        **documento,
        "chegou_em": chegada_informada(documento),
        "do_historico": do_historico,
        "registros": [
            {**registro, "informado_pelo_porto": registro["usuario_id"] is None}
            for registro in documento.get("registros", [])
        ],
        "anuencias": sorted(_anuencias(documento)),
        "proximos_eventos": linha.proximos(SituacaoDaEscala(documento["situacao"])),
        "tempos": linha.tempos(),
        "produtividade": _produtividade(documento),
        "manobra_minima": manobra_minima(Navio(**documento["navio"])),
        "atraso_da_chegada_h": atraso_da_chegada_h(
            documento.get("chegada_prevista"), datetime.now(UTC)
        )
        if documento["situacao"] == SituacaoDaEscala.ESPERADA
        else None,
        "a_completar": para_escala(documento).a_completar,
        "anuncio": {
            **importacao,
            "berco": importacao["recebido"].get("berco"),
            "diferencas": _diferencas(documento),
        }
        if importacao and not do_historico
        else None,
        "volume_estimado": volume_estimado(documento),
    }


def _produtividade(documento: Documento) -> Produtividade | None:
    minima = (documento.get("atracacao") or {}).get("prancha_minima")
    operacoes = para_operacoes(documento)
    if not minima or not operacoes:
        return None
    return produtividade(documento["carga"]["volume"], minima, operacoes, datetime.now(UTC))


def com_ocupantes(
    bercos: list[Documento], atracadas: Mapping[ObjectId, Documento]
) -> list[Documento]:
    """Junta a cada berço o navio atracado nele e os berços livres para onde poderia mudar."""
    do_dominio = [para_berco(berco, ocupado=berco["_id"] in atracadas) for berco in bercos]

    def ocupante(documento: Documento) -> Documento:
        escala = para_escala(documento)
        livres = [berco.id for berco in do_dominio if berco.aceita(escala)]
        return {**com_andamento(documento), "bercos_livres": livres}

    return [
        {
            **berco,
            "escala": ocupante(atracadas[berco["_id"]]) if berco["_id"] in atracadas else None,
        }
        for berco in bercos
    ]


def para_berco(documento: Documento, *, ocupado: bool = False) -> Berco:
    return Berco(
        identificador=documento["identificador"],
        comprimento_max_m=documento["comprimento_max_m"],
        tipos_carga=frozenset(TipoCarga(tipo) for tipo in documento["tipos_carga"]),
        calado_max_m=documento.get("calado_max_m"),
        ocupado=ocupado or bool(documento.get("ocupado_por")),
        em_manutencao=documento["em_manutencao"],
        id=str(documento["_id"]),
    )


def para_previsao_anterior(documento: Documento) -> PrevisaoAnterior | None:
    guardada = documento.get("previsao_anterior")
    return guardada and PrevisaoAnterior(**guardada)


def com_mudanca_na_chegada(escala: Documento, campos: Documento, agora: datetime) -> Documento:
    """Se `campos` muda a chegada prevista, guarda também a anterior, para o alerta."""
    atual = escala.get("chegada_prevista")
    if atual is None or campos.get("chegada_prevista", atual) == atual:
        return campos
    anterior = previsao_anterior(para_previsao_anterior(escala), atual, agora)
    return {**campos, "previsao_anterior": asdict(anterior)}


def para_mare(porto: Documento, mare: Documento) -> JanelaDeMare:
    return JanelaDeMare(
        # A previsão parte do nível médio do mar; a profundidade, do nível de redução
        altura_m=round(mare["altura_m"] + porto["nivel_medio_m"], 2),
        profundidade_canal_m=porto["profundidade_canal_m"],
        limites=LimitesDeAlerta(**porto["limites"]),
    )


def para_condicoes(
    porto: Documento, clima: Documento | None, mare: Documento | None
) -> CondicoesDoPorto:
    limites = LimitesDeAlerta(**porto["limites"])
    return CondicoesDoPorto(
        clima=CondicaoClimatica(clima["vento_ms"], clima["chuva_mm"], limites) if clima else None,
        mare=para_mare(porto, mare) if mare else None,
    )
