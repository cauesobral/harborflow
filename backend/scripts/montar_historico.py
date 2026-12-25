"""Junta os dados abertos das estadias de navios em `scripts/historico/AAAA.csv`.

    uv run python -m scripts.montar_historico 2026 --estadias *.csv --antaq pasta

Só é preciso rodar de novo quando as fontes publicarem mais meses:

- Porto sem Papel, do Ministério de Portos e Aeroportos (licença CC-BY): uma linha por estadia, com
  o navio e os horários, em https://dados.transportes.gov.br/dataset/estadia-embarcacao. Não traz a
  carga nem o berço.
- Estatístico Aquaviário da ANTAQ: berço, operação e carga de cada atracação encerrada, mas sem o
  nome do navio. Na aba "Base de Dados" do painel, baixe Atracação e Carga e extraia os dois .txt.
  O endereço só responde a acessos do Brasil.

Os horários das duas fontes são os de Brasília, e assim ficam no arquivo.
"""

import argparse
import csv
import re
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from itertools import pairwise
from pathlib import Path

from app.dominio.escala import TAXA_POR_HORA, TipoCarga, imo_valido
from app.integracoes.listas_de_navios import berco_de_santos

Linha = dict[str, str]

PASTA = Path(__file__).with_name("historico")
COLUNAS = (
    "porto",
    "duvs",
    "imo",
    "navio",
    "chegou_em",
    "origem",
    "destino",
    "carga",
    "volume",
    "berco",
    "atracou_em",
    "operacao_inicio",
    "operacao_fim",
    "saiu_em",
)
PORTOS = {"BRSSZ": "santos", "BRPNG": "paranagua"}
# Cada terminal privado tem o próprio código na ANTAQ; no Porto sem Papel, vale o do porto
INSTALACOES = {
    "BRSSZ": ("santos", ""),
    "BRSP001": ("santos", "TIPLAM "),
    "BRSP002": ("santos", "TMPC "),
    "BRSP004": ("santos", ""),
    "BRSP005": ("santos", ""),
    "BRSP008": ("santos", "DP World "),
    "BRPNG": ("paranagua", ""),
    "BRPR002": ("paranagua", "Cattalini "),
}
CARGAS = {
    "Carga Conteinerizada": TipoCarga.CONTEINERES,
    "Granel Sólido": TipoCarga.GRANEL_SOLIDO,
    "Granel Líquido e Gasoso": TipoCarga.GRANEL_LIQUIDO,
    "Carga Geral": TipoCarga.CARGA_GERAL,
}
# O registro da atracação em uma fonte pode diferir um pouco do da outra
TOLERANCIA = timedelta(hours=2)


@dataclass(frozen=True, slots=True)
class Passagem:
    """O tempo em um berço. Os horários estão em ordem, ou são None."""

    berco: str
    atracou_em: datetime
    operacao_inicio: datetime | None
    operacao_fim: datetime | None
    saiu_em: datetime | None


@dataclass(frozen=True, slots=True)
class Estadia:
    porto: str
    duvs: tuple[str, ...]
    imo: str
    navio: str
    chegou_em: datetime
    atracou_em: datetime
    saiu_em: datetime | None
    origem: str
    destino: str
    passagens: tuple[Passagem, ...] = ()
    volumes: dict[TipoCarga, float] = field(default_factory=dict)

    @property
    def chegada_conhecida(self) -> bool:
        """Muitos portos, como Paranaguá, repetem na chegada a hora da atracação."""
        return self.chegou_em < self.atracou_em

    @property
    def carga(self) -> tuple[TipoCarga, float] | None:
        """A escala tem um só tipo de carga: fica o que leva mais tempo para operar."""
        if not self.volumes:
            return None
        return max(self.volumes.items(), key=lambda item: item[1] / TAXA_POR_HORA[item[0]])


def ler_estadias(arquivos: Iterable[Path], ano: int) -> list[Estadia]:
    """As estadias para carga ou descarga de quem chegou no ano, sem repetir a mesma viagem."""
    por_duv = {}
    for arquivo in arquivos:
        for linha in _linhas(arquivo, "latin-1"):
            # O trimestre seguinte repete quem ainda não tinha saído, agora com a saída
            if estadia := _estadia(linha, ano):
                por_duv[estadia.porto, estadia.duvs] = estadia
    estadias: list[Estadia] = []
    ultima: dict[tuple[str, str], int] = {}
    for estadia in sorted(por_duv.values(), key=lambda e: (e.chegou_em, e.duvs)):
        navio = (estadia.porto, estadia.imo or estadia.navio)
        i = ultima.get(navio)
        if i is not None and _mesma_viagem(estadias[i], estadia):
            estadias[i] = _juntar(estadias[i], estadia)
        else:
            ultima[navio] = len(estadias)
            estadias.append(estadia)
    return estadias


def _estadia(linha: Linha, ano: int) -> Estadia | None:
    porto = PORTOS.get(linha["Porto - Bitrigrama"])
    motivos = linha["Estadia - Motivos Atracacao"]
    # Como nas listas dos portos, quem não vem operar carga não vira escala
    if porto is None or "arga" not in motivos or "Off-shore" in motivos:
        return None
    chegou_em = _data(linha["Estadia - Chegada no Porto"])
    atracou_em = _data(linha["Estadia - Atracacao"])
    if chegou_em is None or chegou_em.year != ano or atracou_em is None or atracou_em < chegou_em:
        return None
    saiu_em = _data(linha["Estadia - Desatracacao"])
    imo = linha["Embarcacao - IMO"]
    return Estadia(
        porto=porto,
        duvs=(linha["DUV"],),
        imo=imo if imo_valido(imo) else "",
        navio=linha["Embarcacao - Nome"].strip().removesuffix("(REB)").rstrip(),
        chegou_em=chegou_em,
        atracou_em=atracou_em,
        saiu_em=saiu_em if saiu_em and saiu_em >= atracou_em else None,
        origem=_texto(linha["Porto Origem - Nome"]),
        destino=_texto(linha["Porto Destino - Nome"]),
    )


def _mesma_viagem(anterior: Estadia, seguinte: Estadia) -> bool:
    """O navio que descarrega e depois embarca pode ter dois documentos na mesma estadia."""
    if anterior.saiu_em is None:
        return seguinte.chegou_em == anterior.chegou_em
    return seguinte.chegou_em < anterior.saiu_em


def _juntar(uma: Estadia, outra: Estadia) -> Estadia:
    saidas = [e.saiu_em for e in (uma, outra) if e.saiu_em]
    return replace(
        uma,
        duvs=(*uma.duvs, *outra.duvs),
        atracou_em=min(uma.atracou_em, outra.atracou_em),
        saiu_em=max(saidas, default=None),
        destino=outra.destino or uma.destino,
    )


def completar(estadias: list[Estadia], pasta: Path, ano: int) -> list[Estadia]:
    """Acrescenta os berços e a carga das estadias que a ANTAQ já publicou por inteiro."""
    passagens = _passagens(pasta / f"{ano}Atracacao.txt")
    volumes = _volumes(pasta / f"{ano}Carga.txt")
    completas = []
    for estadia in estadias:
        da_estadia = sorted(
            (
                (passagem, atracacao)
                for atracacao, passagem in passagens[estadia.porto, estadia.imo]
                if _dentro(passagem, estadia)
            ),
            key=lambda item: item[0].atracou_em,
        )
        if da_estadia and _inteira(estadia, [passagem for passagem, _ in da_estadia]):
            total: dict[TipoCarga, float] = defaultdict(float)
            for _, atracacao in da_estadia:
                for tipo, volume in volumes[atracacao].items():
                    total[tipo] += volume
            estadia = replace(
                estadia,
                passagens=tuple(passagem for passagem, _ in da_estadia),
                volumes={tipo: volume for tipo, volume in total.items() if volume > 0},
            )
        completas.append(estadia)
    return completas


def _dentro(passagem: Passagem, estadia: Estadia) -> bool:
    return bool(
        estadia.saiu_em
        and passagem.saiu_em
        and passagem.atracou_em >= estadia.atracou_em - TOLERANCIA
        and passagem.saiu_em <= estadia.saiu_em + TOLERANCIA
    )


def _inteira(estadia: Estadia, passagens: list[Passagem]) -> bool:
    """Falso se falta um berço, que a ANTAQ só publica no mês em que o navio sai dele."""
    fim = passagens[-1].saiu_em
    if fim is None or estadia.saiu_em is None:
        return False
    return (
        abs(passagens[0].atracou_em - estadia.atracou_em) <= TOLERANCIA
        and abs(fim - estadia.saiu_em) <= TOLERANCIA
        and passagens[0].atracou_em >= estadia.chegou_em
        and all(
            anterior.saiu_em and anterior.saiu_em <= seguinte.atracou_em
            for anterior, seguinte in pairwise(passagens)
        )
    )


def _passagens(arquivo: Path) -> dict[tuple[str, str], list[tuple[str, Passagem]]]:
    """As atracações de cada navio, pelo porto e pelo IMO."""
    passagens = defaultdict(list)
    for linha in _linhas(arquivo, "utf-8-sig"):
        porto, prefixo = INSTALACOES.get(linha["CDTUP"], ("", ""))
        imo, atracou_em = linha["Nº do IMO"], _data(linha["Data Atracação"])
        if not porto or not imo_valido(imo) or atracou_em is None:
            continue
        saiu_em = _data(linha["Data Desatracação"])
        inicio, fim = _data(linha["Data Início Operação"]), _data(linha["Data Término Operação"])
        em_ordem = inicio and fim and saiu_em and atracou_em <= inicio <= fim <= saiu_em
        passagem = Passagem(
            berco=nome_do_berco(porto, prefixo, linha["Berço"]),
            atracou_em=atracou_em,
            operacao_inicio=inicio if em_ordem else None,
            operacao_fim=fim if em_ordem else None,
            saiu_em=saiu_em,
        )
        passagens[porto, imo].append((linha["IDAtracacao"], passagem))
    return passagens


def _volumes(arquivo: Path) -> dict[str, dict[TipoCarga, float]]:
    """O volume de cada atracação: contêineres em unidades, e o resto em toneladas."""
    volumes: dict[str, dict[TipoCarga, float]] = defaultdict(lambda: defaultdict(float))
    for linha in _linhas(arquivo, "utf-8-sig"):
        tipo = CARGAS.get(linha["Natureza da Carga"])
        # Fora da estatística da ANTAQ, como o contêiner só deslocado a bordo
        if tipo is None or linha["FlagMCOperacaoCarga"] != "1":
            continue
        coluna = "QTCarga" if tipo == TipoCarga.CONTEINERES else "VLPesoCargaBruta"
        volume = float(linha[coluna].replace(",", ".") or 0)
        volumes[linha["IDAtracacao"]][tipo] += volume
    return volumes


def nome_do_berco(porto: str, prefixo: str, berco: str) -> str:
    """Escreve como nas listas do porto: "AL 01" vira "Alamoa 1", e "Berço 201", "201"."""
    if prefixo or porto == "paranagua":
        return prefixo + berco.removeprefix("Berço ").replace(" 0", " ")
    return " + ".join(_berco_publico_de_santos(parte) for parte in berco.split(" + "))


def _berco_publico_de_santos(berco: str) -> str:
    trocas = (
        (r"^AL (?=\d)", "ALAMOA "),
        (r"^CS[ .](?=\d)", "SABOO "),
        (r"^IB ", "I. BARNABE "),
        (r"^ARM FRIG/", "ARMAZEM "),
        (r"^(ARM|ARMAZÉM) (?=\d)", "ARMAZEM "),
        (r"^OUTEIRINHOS", "Outeirinhos"),
        (r"(?<=35)P(?=\d$)", "."),
        (r" 0(?=\d)", " "),
    )
    for de, para in trocas:
        berco = re.sub(de, para, berco)
    return berco_de_santos(berco)


def gravar(estadias: Iterable[Estadia], arquivo: Path) -> None:
    """Uma linha por berço em que o navio atracou, ou uma só se os berços não são conhecidos.

    A chegada fica vazia quando a fonte só repete nela a hora da atracação.
    """
    with arquivo.open("w", encoding="utf-8", newline="") as saida:
        escritor = csv.writer(saida, lineterminator="\n")
        escritor.writerow(COLUNAS)
        for estadia in estadias:
            tipo, volume = estadia.carga or ("", "")
            desconhecida = Passagem("", estadia.atracou_em, None, None, estadia.saiu_em)
            for passagem in estadia.passagens or (desconhecida,):
                escritor.writerow(
                    [
                        estadia.porto,
                        " ".join(estadia.duvs),
                        estadia.imo,
                        estadia.navio,
                        _escrita(estadia.chegou_em if estadia.chegada_conhecida else None),
                        estadia.origem,
                        estadia.destino,
                        tipo,
                        volume and f"{volume:.3f}".rstrip("0").rstrip("."),
                        passagem.berco,
                        _escrita(passagem.atracou_em),
                        _escrita(passagem.operacao_inicio),
                        _escrita(passagem.operacao_fim),
                        _escrita(passagem.saiu_em),
                    ]
                )


def _linhas(arquivo: Path, codificacao: str) -> Iterator[Linha]:
    with arquivo.open(encoding=codificacao, newline="") as texto:
        # O Porto sem Papel alterna entre vírgula e ponto e vírgula
        separador = max(",;", key=texto.readline().count)
        texto.seek(0)
        yield from csv.DictReader(texto, delimiter=separador)


def _texto(texto: str) -> str:
    return "" if texto == "NULL" else " ".join(texto.split())


def _data(texto: str) -> datetime | None:
    """Lê "2026-01-15 17:00:00.0000000" e "15/01/2026 17:00", conforme o arquivo."""
    if not _texto(texto):
        return None
    formato = "%Y-%m-%d %H:%M" if texto[4] == "-" else "%d/%m/%Y %H:%M"
    return datetime.strptime(texto[:16], formato)


def _escrita(em: datetime | None) -> str:
    return f"{em:%Y-%m-%d %H:%M}" if em else ""


def main() -> None:
    parser = argparse.ArgumentParser(description="Monta o histórico a partir dos dados abertos.")
    parser.add_argument("ano", type=int)
    parser.add_argument("--estadias", type=Path, nargs="+", required=True)
    parser.add_argument("--antaq", type=Path, required=True, help="pasta com os .txt extraídos")
    opcoes = parser.parse_args()
    estadias = completar(ler_estadias(opcoes.estadias, opcoes.ano), opcoes.antaq, opcoes.ano)
    PASTA.mkdir(exist_ok=True)
    gravar(estadias, PASTA / f"{opcoes.ano}.csv")
    com_carga = sum(estadia.carga is not None for estadia in estadias)
    print(f"estadias: {len(estadias)}, com carga e berço: {com_carga}")


if __name__ == "__main__":
    main()
