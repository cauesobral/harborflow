from dataclasses import dataclass

from app.dominio.escala import Escala, TipoCarga


@dataclass(frozen=True, slots=True)
class Berco:
    identificador: str
    comprimento_max_m: float
    tipos_carga: frozenset[TipoCarga]
    calado_max_m: float | None = None  # no nível de redução, sem contar com a maré
    ocupado: bool = False
    em_manutencao: bool = False
    id: str | None = None

    def comporta(self, escala: Escala) -> bool:
        """Se o navio cabe no berço, mesmo que ele não esteja livre agora."""
        return self.serve_para(escala) and (
            self.calado_max_m is None or escala.calado_m <= self.calado_max_m
        )

    def serve_para(self, escala: Escala) -> bool:
        """Se aceita a carga e o comprimento, sem olhar o calado."""
        return (
            escala.carga.tipo in self.tipos_carga
            and escala.navio.comprimento_m <= self.comprimento_max_m
        )

    def aceita(self, escala: Escala) -> bool:
        return not self.ocupado and not self.em_manutencao and self.comporta(escala)
