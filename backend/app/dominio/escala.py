from dataclasses import dataclass
from datetime import datetime, time, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo


class TipoCarga(StrEnum):
    """Os quatro perfis de carga das estatísticas da ANTAQ."""

    CONTEINERES = "CONTEINERES"
    GRANEL_SOLIDO = "GRANEL_SOLIDO"
    GRANEL_LIQUIDO = "GRANEL_LIQUIDO"
    CARGA_GERAL = "CARGA_GERAL"

    @classmethod
    def _missing_(cls, value: object) -> "TipoCarga | None":
        """Lê os nomes antigos enquanto `scripts.importar_json` não atualiza o banco."""
        return {"GRANEL": cls.GRANEL_SOLIDO, "PETROLEO": cls.GRANEL_LIQUIDO}.get(str(value))


class SituacaoDaEscala(StrEnum):
    ESPERADA = "ESPERADA"  # anunciada, ainda não chegou ao porto
    NA_FILA = "NA_FILA"  # fundeada, à espera de berço
    ATRACADA = "ATRACADA"
    CONCLUIDA = "CONCLUIDA"
    CANCELADA = "CANCELADA"


class TipoDeAtracacao(StrEnum):
    """Prioridade do navio na programação, da maior para a menor, como nas normas de Santos."""

    IMEDIATA = "IMEDIATA"  # passa à frente de todos: emergência, navio de guerra
    PREFERENCIAL = "PREFERENCIAL"  # o berço tem preferência para a carga ou o serviço
    PRIORITARIA = "PRIORITARIA"  # prioridade prevista em norma para o tipo de operação
    SEQUENCIAL = "SEQUENCIAL"  # ordem de chegada, a regra geral


class Anuente(StrEnum):
    """Órgãos que liberam a escala no Porto sem Papel."""

    ANVISA = "ANVISA"
    AUTORIDADE_PORTUARIA = "AUTORIDADE_PORTUARIA"
    MARINHA = "MARINHA"
    POLICIA_FEDERAL = "POLICIA_FEDERAL"
    RECEITA_FEDERAL = "RECEITA_FEDERAL"
    VIGIAGRO = "VIGIAGRO"


# Contêineres em unidades por hora; as outras cargas em toneladas por hora
TAXA_POR_HORA = {
    TipoCarga.CONTEINERES: 60,
    TipoCarga.GRANEL_SOLIDO: 2000,
    TipoCarga.GRANEL_LIQUIDO: 3000,
    TipoCarga.CARGA_GERAL: 200,
}


BRASILIA = ZoneInfo("America/Sao_Paulo")

# Antes disso, o navio pode só não ter entrado ainda na lista de quem chegou
ATRASO_TOLERADO = timedelta(hours=3)


def atraso_da_chegada_h(prevista: datetime | None, agora: datetime) -> float | None:
    """Há quantas horas venceu a previsão de um navio que ainda não chegou."""
    if prevista is None:
        return None
    # Santos muitas vezes informa só o dia, que é gravado como meia-noite e vale até o fim
    if prevista.astimezone(BRASILIA).time() == time.min:
        prevista += timedelta(days=1)
    if agora - prevista < ATRASO_TOLERADO:
        return None
    return (agora - prevista) / timedelta(hours=1)


@dataclass(frozen=True, slots=True)
class Navio:
    nome: str
    comprimento_m: float | None  # None se o porto não informou
    capacidade: float | None = None
    imo: str | None = None
    boca_m: float | None = None
    arqueacao_bruta: float | None = None


def imo_valido(imo: str) -> bool:
    """Confere o último dos sete dígitos: 9074729 soma 9x7 + 0x6 + 7x5 + 4x4 + 7x3 + 2x2 = 139."""
    if len(imo) != 7 or not (imo.isascii() and imo.isdigit()):
        return False
    soma = sum(int(digito) * peso for digito, peso in zip(imo, range(7, 1, -1), strict=False))
    return soma % 10 == int(imo[-1])


@dataclass(frozen=True, slots=True)
class Carga:
    """Tipo e volume só são None no histórico, quando nenhuma fonte os publicou."""

    tipo: TipoCarga | None
    volume: float | None
    origem: str
    destino: str


@dataclass(frozen=True, slots=True)
class Escala:
    """Passagem de um navio por um porto. O calado é o desta viagem, com a carga atual."""

    navio: Navio
    carga: Carga
    calado_m: float | None  # None se o porto não informou
    chegou_em: datetime
    tipo_de_atracacao: TipoDeAtracacao = TipoDeAtracacao.SEQUENCIAL
    anuencias: frozenset[Anuente] = frozenset(Anuente)
    # Muda quando o navio perde a vez; sem isso, vale a chegada
    na_fila_desde: datetime | None = None
    # Falso quando `chegou_em` é só uma aproximação, porque o porto não informou a hora
    chegada_conhecida: bool = True
    id: str = ""  # vazio só fora do banco, como nos testes

    @property
    def posicao_na_fila(self) -> datetime:
        return self.na_fila_desde or self.chegou_em

    @property
    def anuencias_pendentes(self) -> list[Anuente]:
        """Quem ainda não liberou o navio. Sem todas as anuências, ele não atraca."""
        return [anuente for anuente in Anuente if anuente not in self.anuencias]

    @property
    def a_completar(self) -> bool:
        """Se faltam dados do navio, o que acontece com os importados. Assim, ele não atraca."""
        return None in (self.navio.capacidade, self.navio.comprimento_m, self.calado_m)

    @property
    def tempo_estimado_h(self) -> float:
        if self.carga.tipo is None or self.carga.volume is None:
            raise ValueError("sem a carga, não há como estimar o tempo de operação")
        return self.carga.volume / TAXA_POR_HORA[self.carga.tipo]
