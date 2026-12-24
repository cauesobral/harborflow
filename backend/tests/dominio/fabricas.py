from collections.abc import Iterable
from datetime import UTC, datetime, timedelta

from app.dominio.escala import Anuente, Carga, Escala, Navio, TipoCarga, TipoDeAtracacao

CHEGADA = datetime(2026, 1, 1, 8, tzinfo=UTC)


def escala(
    nome: str = "Teste",
    *,
    calado_m: float = 12.0,
    comprimento_m: float = 200.0,
    tipo: TipoCarga = TipoCarga.GRANEL_SOLIDO,
    volume: float = 2000.0,
    horas_depois: int = 0,
    prioridade: TipoDeAtracacao = TipoDeAtracacao.SEQUENCIAL,
    anuencias: Iterable[Anuente] = tuple(Anuente),
) -> Escala:
    return Escala(
        navio=Navio(nome=nome, comprimento_m=comprimento_m, capacidade=50_000.0),
        carga=Carga(tipo=tipo, volume=volume, origem="Santos", destino="Roterdã"),
        calado_m=calado_m,
        chegou_em=CHEGADA + timedelta(hours=horas_depois),
        tipo_de_atracacao=prioridade,
        anuencias=frozenset(anuencias),
        id=nome,
    )
