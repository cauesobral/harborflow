"""Conversão dos documentos do MongoDB para o domínio."""

from app.banco import Documento
from app.dominio.berco import Berco
from app.dominio.escala import Carga, Escala, Navio, TipoCarga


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
