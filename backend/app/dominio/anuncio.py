"""Navio anunciado pela autoridade portuária: a carga, a viagem e o que muda na escala."""

import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from unicodedata import normalize

from app.dominio.escala import TAXA_POR_HORA, TipoCarga

# Datas mais próximas que isto são da mesma viagem: ninguém volta ao porto tão depressa
MESMA_VIAGEM = timedelta(days=3)

# A ordem importa: "automóveis de passageiros" é carga geral, e "óleo de milho" é líquido
MERCADORIAS = {
    TipoCarga.CONTEINERES: r"CONTEINER|CONTENTOR",
    TipoCarga.CARGA_GERAL: r"VEICUL|AUTOMOVE|CELULOSE|CARGA GERAL|PASTA QUIM|BOBINA|CORREIA",
    TipoCarga.GRANEL_LIQUIDO: (
        r"OLEO|DIESEL|GASOLINA|LIQUID|LIQUEFEITO|\bGLP\b|\bGAS\b|ETHANOL|ETANOL|METANOL|ALCOOL"
        r"|NAFTA|QUEROSENE|SODA CAUSTICA|PRODUTOS QUIMICOS|\bSUCOS?\b"
    ),
    TipoCarga.GRANEL_SOLIDO: (
        r"A GRANEL|SOLIDO|SOJA|MILHO|TRIGO|SORGO|CEVADA|MALTE|FARELO|ACUCAR|\bSAL\b|FERTILIZ|ADUBO"
        r"|UREIA|CLORETO|SULFATO|NITRATO|FOSFATO|\bMAP\b|\bDAP\b|ENXOFRE|CARVAO|MINERIO"
    ),
}


def tipo_da_mercadoria(mercadoria: str) -> TipoCarga | None:
    """None para o que não é carga, como passageiros, ou não dá para reconhecer."""
    sem_acentos = normalize("NFKD", mercadoria).encode("ascii", "ignore").decode().upper()
    return next(
        (tipo for tipo, termos in MERCADORIAS.items() if re.search(termos, sem_acentos)), None
    )


@dataclass(frozen=True, slots=True)
class Lote:
    """Uma mercadoria a embarcar ou descarregar.

    Lotes da mesma parcela dividem o volume: o porto informa o total e o repete em cada mercadoria.
    """

    mercadoria: str
    tipo: TipoCarga
    volume: float
    parcela: str


@dataclass(frozen=True, slots=True)
class Anuncio:
    """Viagem anunciada. As chaves são os números que o porto deu a ela, que não mudam."""

    chaves: tuple[str, ...]
    imo: str
    nome: str
    comprimento_m: float
    calado_m: float
    chegada_prevista: datetime
    lotes: tuple[Lote, ...]
    capacidade: float | None = None
    bandeira: str | None = None

    @property
    def tipo_carga(self) -> TipoCarga:
        """A escala tem um só tipo de carga: fica o que leva mais tempo para operar."""
        return max(self._volumes(), key=lambda tipo: self._volumes()[tipo] / TAXA_POR_HORA[tipo])

    @property
    def volume(self) -> float:
        return self._volumes()[self.tipo_carga]

    @property
    def mercadorias(self) -> str:
        return ", ".join(dict.fromkeys(lote.mercadoria for lote in self.lotes))

    def _volumes(self) -> dict[TipoCarga, float]:
        volumes: dict[TipoCarga, float] = {}
        # Das mercadorias que dividem uma parcela, conta a primeira
        for lote in {lote.parcela: lote for lote in reversed(self.lotes)}.values():
            volumes[lote.tipo] = volumes.get(lote.tipo, 0) + lote.volume
        return volumes


def juntar_viagens(anuncios: Iterable[Anuncio]) -> list[Anuncio]:
    """O porto repete o navio que descarrega e depois embarca; aqui, é uma escala só."""
    viagens: list[Anuncio] = []
    for anuncio in sorted(anuncios, key=lambda a: (a.imo, a.chegada_prevista)):
        anterior = viagens[-1] if viagens else None
        if (
            anterior
            and anterior.imo == anuncio.imo
            and anuncio.chegada_prevista - anterior.chegada_prevista <= MESMA_VIAGEM
        ):
            # A mesma carga em dois documentos é um registro refeito, não carga em dobro
            refeito = anterior.chaves != anuncio.chaves and _carga(anterior) == _carga(anuncio)
            viagens[-1] = replace(
                anterior,
                chaves=tuple(dict.fromkeys(anterior.chaves + anuncio.chaves)),
                lotes=anterior.lotes if refeito else anterior.lotes + anuncio.lotes,
            )
        else:
            viagens.append(anuncio)
    return viagens


def _carga(anuncio: Anuncio) -> list[tuple[str, float]]:
    return sorted((lote.mercadoria, lote.volume) for lote in anuncio.lotes)
