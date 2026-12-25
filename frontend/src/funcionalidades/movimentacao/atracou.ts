import type { Escala, EscalaDoHistorico } from '@/api/cliente'
import { momentoOuNada } from '@/componentes/formatos'

/** A hora da primeira atracação: uma mudança de berço não é uma nova chegada ao cais. */
export function atracou({ atracacoes_anteriores, atracacao }: Escala | EscalaDoHistorico) {
  const primeira = atracacoes_anteriores[0] ?? atracacao
  return primeira && momentoOuNada(primeira.inicio)
}
