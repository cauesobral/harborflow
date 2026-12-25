"""O que a autoridade portuária publica sobre um navio: onde ele está, a carga e os horários."""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from unicodedata import normalize

from app.dominio.escala import TAXA_POR_HORA, SituacaoDaEscala, TipoCarga

# Datas mais próximas que isto são da mesma viagem: ninguém volta ao porto tão depressa
MESMA_VIAGEM = timedelta(days=3)

# Informam só o peso dos contêineres, e a quantidade é calculada a partir dele
ESTIMAM_CONTEINERES = frozenset({"santos"})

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
    """Uma viagem publicada pelo porto. None é o que ele não informou.

    As chaves são os números que o porto deu à viagem, que não mudam.
    """

    chaves: tuple[str, ...]
    imo: str | None
    nome: str
    comprimento_m: float | None
    calado_m: float | None
    chegada_prevista: datetime | None
    lotes: tuple[Lote, ...]
    capacidade: float | None = None
    bandeira: str | None = None
    situacao: SituacaoDaEscala = SituacaoDaEscala.ESPERADA
    # O berço em que está, em que esteve ou para o qual está programado
    berco: str | None = None
    chegou_em: datetime | None = None
    atracou_em: datetime | None = None
    saiu_em: datetime | None = None

    @property
    def no_porto(self) -> bool:
        return self.situacao in (SituacaoDaEscala.NA_FILA, SituacaoDaEscala.ATRACADA)

    @property
    def data(self) -> datetime | None:
        """A que melhor situa a viagem no tempo."""
        return self.chegou_em or self.chegada_prevista or self.atracou_em or self.saiu_em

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


@dataclass(frozen=True, slots=True)
class Leitura:
    """O que as páginas de um porto mostravam em um momento."""

    anuncios: list[Anuncio]
    # Navios que ocupam um berço sem carga a operar, como os de passageiros, pelo nome do berço
    sem_carga: Mapping[str, str] = field(default_factory=dict)


def juntar_viagens(anuncios: Iterable[Anuncio]) -> list[Anuncio]:
    """O porto repete o navio que descarrega e depois embarca; aqui, é uma escala só."""
    viagens: list[Anuncio] = []
    # Quem está no porto vem antes: vale onde o navio está, e não o que estava previsto
    for anuncio in sorted(anuncios, key=_ordem_de_leitura):
        for i, outra in enumerate(viagens):
            if _mesma_viagem(outra, anuncio):
                viagens[i] = _juntar(outra, anuncio)
                break
        else:
            viagens.append(anuncio)
    return viagens


def _ordem_de_leitura(anuncio: Anuncio) -> tuple[int, float]:
    ordem = (
        SituacaoDaEscala.ATRACADA,
        SituacaoDaEscala.NA_FILA,
        SituacaoDaEscala.CONCLUIDA,
        SituacaoDaEscala.ESPERADA,
    )
    return ordem.index(anuncio.situacao), anuncio.data.timestamp() if anuncio.data else 0


def _mesma_viagem(uma: Anuncio, outra: Anuncio) -> bool:
    if set(uma.chaves) & set(outra.chaves):
        return True
    if uma.imo is None or uma.imo != outra.imo:
        return False
    # Um navio só pode estar em um lugar do porto
    if uma.no_porto and outra.no_porto:
        return True
    return (
        uma.data is not None
        and outra.data is not None
        and abs(uma.data - outra.data) <= MESMA_VIAGEM
    )


def _juntar(anterior: Anuncio, anuncio: Anuncio) -> Anuncio:
    # A mesma carga em dois documentos é um registro refeito, não carga em dobro
    refeito = anterior.chaves != anuncio.chaves and _carga(anterior) == _carga(anuncio)
    # O navio que voltou a fundear também pode ter outra programação, sem a atracação anterior
    faltam = {
        campo: getattr(anuncio, campo)
        for campo in ("comprimento_m", "calado_m", "chegada_prevista", "capacidade", "bandeira")
        if getattr(anterior, campo) is None
    }
    if anuncio.situacao == anterior.situacao:
        faltam |= {
            campo: getattr(anuncio, campo)
            for campo in ("berco", "chegou_em", "atracou_em", "saiu_em")
            if getattr(anterior, campo) is None
        }
    return replace(
        anterior,
        chaves=tuple(dict.fromkeys(anterior.chaves + anuncio.chaves)),
        lotes=anterior.lotes if refeito else anterior.lotes + anuncio.lotes,
        **faltam,
    )


def _carga(anuncio: Anuncio) -> list[tuple[str, float]]:
    return sorted((lote.mercadoria, lote.volume) for lote in anuncio.lotes)
