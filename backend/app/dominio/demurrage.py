"""Demurrage (sobre-estadia): o que o afretador paga ao armador pelo atraso do navio.

Segue as Laytime Definitions for Charter Parties, 2013, da BIMCO. A estadia é o tempo combinado
para carregar ou descarregar. Quando ela acaba, cada dia custa o valor do contrato, com as frações
de dia em proporção. A espera por um berço também gasta a estadia, porque o navio dá o aviso de
prontidão no fundeadouro.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from app.dominio.escala import TipoCarga

# O porta-contêineres faz linha regular, sem estadia combinada para o navio. A demurrage de
# contêiner é outra cobrança: a da devolução atrasada da caixa.
SEM_ESTADIA = frozenset({TipoCarga.CONTEINERES})


@dataclass(frozen=True, slots=True)
class Contrato:
    estadia_h: float
    valor_por_dia: float

    def demurrage(self, chegada: datetime, saida: datetime) -> float:
        """Conta a estadia corrida, da chegada à saída, sem descontar chuva nem feriados."""
        excedente = saida - chegada - timedelta(hours=self.estadia_h)
        return max(excedente / timedelta(days=1), 0.0) * self.valor_por_dia


def tem_estadia(carga: TipoCarga | None) -> bool:
    return carga not in SEM_ESTADIA
