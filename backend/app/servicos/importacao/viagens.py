"""Reconhece a qual escala do banco pertence cada navio que o porto anuncia."""

from collections.abc import Iterable, Sequence
from datetime import datetime, timedelta

from app.banco import Documento
from app.dominio.anuncio import MESMA_VIAGEM, Anuncio
from app.dominio.escala import SituacaoDaEscala

# As listas vão meses à frente; mais que isto não cabe no plano de berços
ANTECEDENCIA = timedelta(days=7)
ATRASO_MAXIMO = timedelta(days=1)


def entra_agora(anuncio: Anuncio, agora: datetime) -> bool:
    if anuncio.situacao != SituacaoDaEscala.ESPERADA:
        return True
    return (
        anuncio.chegada_prevista is not None
        and -ATRASO_MAXIMO <= anuncio.chegada_prevista - agora <= ANTECEDENCIA
    )


def escalas_das_viagens(
    anuncios: Iterable[Anuncio], escalas: Sequence[Documento], agora: datetime
) -> list[tuple[Anuncio, Documento | None]]:
    """A escala de cada anúncio, sem usar a mesma para dois."""
    livres = {escala["_id"]: escala for escala in escalas}
    viagens = []
    for anuncio in anuncios:
        escala = _escala_da_viagem(anuncio, livres.values(), agora)
        if escala:
            del livres[escala["_id"]]
        viagens.append((anuncio, escala))
    return viagens


def _escala_da_viagem(
    anuncio: Anuncio, escalas: Iterable[Documento], agora: datetime
) -> Documento | None:
    """Pelo número da viagem ou, sem ele, pelo navio e pela data."""
    do_navio = []
    for escala in escalas:
        if set(anuncio.chaves) & set(escala.get("importacao", {}).get("chaves", [])):
            return escala
        if _mesmo_navio(anuncio, escala):
            do_navio.append(escala)
    if anuncio.no_porto:
        # Um navio só pode estar em um lugar do porto, qualquer que seja a data
        for escala in do_navio:
            if escala["situacao"] in (SituacaoDaEscala.NA_FILA, SituacaoDaEscala.ATRACADA):
                return escala
    referencia = anuncio.data or agora
    for escala in do_navio:
        data = escala.get("chegou_em") or escala.get("chegada_prevista")
        if data and abs(data - referencia) <= MESMA_VIAGEM:
            return escala
    return None


def _mesmo_navio(anuncio: Anuncio, escala: Documento) -> bool:
    imo = escala["navio"].get("imo")
    if anuncio.imo and imo:
        return anuncio.imo == imo
    # A página dos atracados de Santos só traz o nome. Vale para quem ainda não saiu
    encerradas = (SituacaoDaEscala.CONCLUIDA, SituacaoDaEscala.CANCELADA)
    return (
        escala["navio"]["nome"].casefold() == anuncio.nome.casefold()
        and escala["situacao"] not in encerradas
    )
