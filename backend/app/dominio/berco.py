from dataclasses import dataclass

from app.dominio.escala import Escala, TipoCarga


@dataclass(frozen=True, slots=True)
class Berco:
    identificador: str
    comprimento_max_m: float
    tipos_carga: frozenset[TipoCarga]
    ocupado: bool = False
    em_manutencao: bool = False
    id: str | None = None

    def aceita(self, escala: Escala) -> bool:
        return (
            not self.ocupado
            and not self.em_manutencao
            and escala.carga.tipo in self.tipos_carga
            and escala.navio.comprimento_m <= self.comprimento_max_m
        )
