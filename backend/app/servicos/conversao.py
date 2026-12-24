"""Conversão dos documentos do MongoDB para o domínio."""

from app.banco import Documento
from app.dominio.berco import Berco
from app.dominio.escala import (
    Anuente,
    Carga,
    Escala,
    Navio,
    SituacaoDaEscala,
    TipoCarga,
    TipoDeAtracacao,
)
from app.dominio.movimentacao import Evento, LinhaDoTempo, Marco
from app.dominio.risco import CondicaoClimatica, CondicoesDoPorto, JanelaDeMare, LimitesDeAlerta


def para_escala(documento: Documento) -> Escala:
    carga = documento["carga"]
    return Escala(
        navio=Navio(**documento["navio"]),
        carga=Carga(**{**carga, "tipo": TipoCarga(carga["tipo"])}),
        calado_m=documento["calado_m"],
        chegou_em=documento["chegou_em"],
        tipo_de_atracacao=TipoDeAtracacao(
            documento.get("tipo_de_atracacao", TipoDeAtracacao.SEQUENCIAL)
        ),
        anuencias=_anuencias(documento),
        id=str(documento["_id"]),
    )


def _anuencias(documento: Documento) -> frozenset[Anuente]:
    """Os navios anteriores ao controle de anuências não têm o campo e contam como liberados."""
    return frozenset(Anuente(anuente) for anuente in documento.get("anuencias", Anuente))


# Campo da atracação em que fica o horário de cada evento
CAMPOS_DA_ATRACACAO = {
    Evento.ATRACACAO: "inicio",
    Evento.INICIO_DA_OPERACAO: "operacao_inicio",
    Evento.FIM_DA_OPERACAO: "operacao_fim",
    Evento.DESATRACACAO: "fim",
}


def para_linha_do_tempo(documento: Documento) -> LinhaDoTempo:
    atracacao = documento.get("atracacao") or {}
    horarios = [(Evento.CHEGADA, documento.get("chegou_em"))]
    horarios += [(evento, atracacao.get(campo)) for evento, campo in CAMPOS_DA_ATRACACAO.items()]
    return LinhaDoTempo([Marco(evento, em) for evento, em in horarios if em is not None])


def com_andamento(documento: Documento) -> Documento:
    """Acrescenta à escala o que pode ser registrado em seguida e os tempos já decorridos."""
    linha = para_linha_do_tempo(documento)
    return {
        **documento,
        "anuencias": sorted(_anuencias(documento)),
        "proximos_eventos": linha.proximos(SituacaoDaEscala(documento["situacao"])),
        "tempos": linha.tempos(),
    }


def para_berco(documento: Documento, *, ocupado: bool = False) -> Berco:
    return Berco(
        identificador=documento["identificador"],
        comprimento_max_m=documento["comprimento_max_m"],
        tipos_carga=frozenset(TipoCarga(tipo) for tipo in documento["tipos_carga"]),
        calado_max_m=documento.get("calado_max_m"),
        ocupado=ocupado,
        em_manutencao=documento["em_manutencao"],
        id=str(documento["_id"]),
    )


def para_condicoes(
    porto: Documento, clima: Documento | None, mare: Documento | None
) -> CondicoesDoPorto:
    limites = LimitesDeAlerta(**porto["limites"])
    return CondicoesDoPorto(
        clima=clima and CondicaoClimatica(clima["vento_ms"], clima["chuva_mm"], limites),
        mare=mare
        and JanelaDeMare(
            # A previsão parte do nível médio do mar; a profundidade, do nível de redução
            altura_m=round(mare["altura_m"] + porto["nivel_medio_m"], 2),
            profundidade_canal_m=porto["profundidade_canal_m"],
            limites=limites,
        ),
    )
