import type { Escala, Evento, Painel } from '@/api/cliente'
import { DialogoDeBerco } from './DialogoDeBerco'
import { DialogoDeEvento } from './DialogoDeEvento'
import { Diario } from './Diario'

export type Janela = { escala: Escala; acao: Evento | 'DIARIO' }

/** Abre a janela que registra cada evento, ou o diário do navio. */
export function JanelaDaEscala({
  janela: { escala, acao },
  painel,
  aoFechar,
}: {
  janela: Janela
  painel: Painel
  aoFechar: () => void
}) {
  if (acao === 'DIARIO') {
    return <Diario escala={escala} portoId={painel.porto.id} aoFechar={aoFechar} />
  }
  if (acao !== 'ATRACACAO' && acao !== 'MUDANCA_DE_BERCO') {
    return <DialogoDeEvento escala={escala} evento={acao} painel={painel} aoFechar={aoFechar} />
  }
  // Os berços livres vêm do painel mais recente, que pode mudar com a janela aberta
  const candidatas = [...painel.fila, ...painel.bercos.flatMap((berco) => berco.escala ?? [])]
  const atual = candidatas.find((candidata) => candidata.id === escala.id)
  return atual && <DialogoDeBerco escala={atual} painel={painel} aoFechar={aoFechar} />
}
