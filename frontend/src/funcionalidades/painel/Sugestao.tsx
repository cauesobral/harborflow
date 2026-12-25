import type { EscalaNaFila, Painel } from '@/api/cliente'
import { usePodeOperar } from '@/app/porto'
import { Botao } from '@/componentes/Botao'
import { metros, nomeDoBerco, POLITICAS } from '@/componentes/formatos'

type Props = {
  painel: Painel
  sugerido?: EscalaNaFila
  aoAtracar: (escala: EscalaNaFila) => void
}

export function Sugestao({ painel, sugerido, aoAtracar }: Props) {
  const podeOperar = usePodeOperar()
  const { sugestao } = painel
  return (
    <section aria-labelledby="titulo-da-sugestao" className="bg-creme">
      <div className="mx-auto flex max-w-7xl flex-wrap items-end justify-between gap-x-8 gap-y-4 px-5 py-6">
        <div>
          <h1 id="titulo-da-sugestao">
            {sugestao
              ? `Próxima atracação: ${sugestao.navio} no ${nomeDoBerco(sugestao.berco)}`
              : 'Nenhuma atracação possível agora'}
          </h1>
          <p className="mt-1.5 max-w-prose text-suave">{explicacao(painel, sugerido)}</p>
        </div>
        {podeOperar && sugerido && (
          <Botao onClick={() => aoAtracar(sugerido)}>Atracar {sugerido.navio.nome}</Botao>
        )}
      </div>
    </section>
  )
}

function explicacao(painel: Painel, sugerido?: EscalaNaFila): string {
  const { sugestao, fila, bercos, clima, mare } = painel
  if (sugestao) {
    const frases = [`Política em uso: ${POLITICAS[sugestao.politica].nome.toLowerCase()}.`]
    if (mare && sugerido?.calado_m) {
      const folga = mare.profundidade_disponivel_m - sugerido.calado_m
      frases.push(`Sobram ${metros(folga)} de água sob a quilha.`)
    }
    if (!mare) frases.push('Sem previsão de maré: confira a profundidade antes de atracar.')
    if (!clima) frases.push('Sem previsão do tempo: confira o vento antes de atracar.')
    return frases.join(' ')
  }
  if (bercos.length === 0) return 'Este porto ainda não tem berços cadastrados.'
  if (fila.length === 0) return 'A fila está vazia.'
  if (bercos.every((berco) => berco.escala || berco.ocupado_por || berco.em_manutencao)) {
    return 'Não há berço livre: a próxima atracação espera a saída de um navio.'
  }
  return 'Os navios da fila não cabem nos berços livres, esperam o vento ou a maré, ou ainda faltam as anuências ou os dados deles.'
}
