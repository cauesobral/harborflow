"""Conversão dos documentos do MongoDB para o domínio."""

from app.banco import Documento
from app.dominio.berco import Berco
from app.dominio.escala import Carga, Escala, Navio, TipoCarga
from app.dominio.risco import CondicaoClimatica, CondicoesDoPorto, JanelaDeMare, LimitesDeAlerta


def para_escala(documento: Documento) -> Escala:
    carga = documento["carga"]
    return Escala(
        navio=Navio(**documento["navio"]),
        carga=Carga(**{**carga, "tipo": TipoCarga(carga["tipo"])}),
        calado_m=documento["calado_m"],
        chegou_em=documento["chegou_em"],
        id=str(documento["_id"]),
    )


def para_berco(documento: Documento, *, ocupado: bool = False) -> Berco:
    return Berco(
        identificador=documento["identificador"],
        comprimento_max_m=documento["comprimento_max_m"],
        tipos_carga=frozenset(TipoCarga(tipo) for tipo in documento["tipos_carga"]),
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
