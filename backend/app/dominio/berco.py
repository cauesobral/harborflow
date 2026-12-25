from dataclasses import dataclass

from app.dominio.escala import Escala, TipoCarga


@dataclass(frozen=True, slots=True)
class Berco:
    identificador: str
    comprimento_max_m: float | None  # None se o porto não informa um limite
    tipos_carga: frozenset[TipoCarga]
    calado_max_m: float | None = None  # no nível de redução, sem contar com a maré
    ocupado: bool = False
    em_manutencao: bool = False
    id: str = ""  # vazio só fora do banco, como nos testes

    @property
    def disponivel(self) -> bool:
        return not self.ocupado and not self.em_manutencao

    def comporta(self, escala: Escala) -> bool:
        """Se o navio cabe no berço, mesmo que ele não esteja livre agora."""
        return self.serve_para(escala) and self._cabe_no_calado(escala)

    def serve_para(self, escala: Escala) -> bool:
        """Se aceita a carga e o comprimento, sem olhar o calado."""
        return escala.carga.tipo in self.tipos_carga and self._cabe_no_comprimento(escala)

    def pode_servir(self, escala: Escala) -> bool:
        """Como `comporta`, mas uma medida que falta informar não elimina o berço."""
        return (
            escala.carga.tipo in self.tipos_carga
            and (escala.navio.comprimento_m is None or self._cabe_no_comprimento(escala))
            and (escala.calado_m is None or self._cabe_no_calado(escala))
        )

    def aceita(self, escala: Escala) -> bool:
        return self.disponivel and self.comporta(escala)

    def _cabe_no_comprimento(self, escala: Escala) -> bool:
        return _dentro(escala.navio.comprimento_m, self.comprimento_max_m)

    def _cabe_no_calado(self, escala: Escala) -> bool:
        return _dentro(escala.calado_m, self.calado_max_m)


def _dentro(medida: float | None, limite: float | None) -> bool:
    """Uma medida desconhecida nunca passa por um limite conhecido."""
    return limite is None or (medida is not None and medida <= limite)
