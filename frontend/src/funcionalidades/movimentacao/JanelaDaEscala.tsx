import type { Escala, Evento, Painel } from '@/api/cliente'
import { DialogoDeBerco } from './DialogoDeBerco'
import { DialogoDeEvento } from './DialogoDeEvento'
import { Diario } from './Diario'

export type Janela = { escala: Escala; acao: Evento | 'DIARIO' }

/** Abre a janela que registra cada evento, ou o diário do navio. */
export function JanelaDaEscala({
  janela: { escala: aberta, acao },
  painel,
  aoFechar,
}: {
  janela: Janela
  painel: Painel
  aoFechar: () => void
}) {
  // O painel é recarregado com a janela aberta: ela acompanha o navio, enquanto ele estiver lá
  const comBerco = [...painel.fila, ...painel.bercos.flatMap((berco) => berco.escala ?? [])]
  const atual = comBerco.find(({ id }) => id === aberta.id)
  const escala = atual ?? painel.esperadas.find(({ id }) => id === aberta.id) ?? aberta
  if (acao === 'DIARIO') {
    return <Diario escala={escala} portoId={painel.porto.id} aoFechar={aoFechar} />
  }
  if (acao !== 'ATRACACAO' && acao !== 'MUDANCA_DE_BERCO') {
    return <DialogoDeEvento escala={escala} evento={acao} painel={painel} aoFechar={aoFechar} />
  }
  return atual && <DialogoDeBerco escala={atual} painel={painel} aoFechar={aoFechar} />
}
