import type { EscalaNaFila, Painel } from '@/api/cliente'
import { usePodeOperar } from '@/app/porto'
import { Botao } from '@/componentes/Botao'
import { metros, POLITICAS } from '@/componentes/formatos'

type Props = {
  painel: Painel
  sugerido?: EscalaNaFila
  ocupado: boolean
  aoAtracar: () => void
  aoAvancarTurno: () => void
}

export function Sugestao({ painel, sugerido, ocupado, aoAtracar, aoAvancarTurno }: Props) {
  const podeOperar = usePodeOperar()
  const { sugestao, bercos } = painel
  const haNavioAtracado = bercos.some((berco) => berco.escala)
  return (
    <section aria-labelledby="titulo-da-sugestao" className="bg-creme">
      <div className="mx-auto flex max-w-7xl flex-wrap items-end justify-between gap-x-8 gap-y-4 px-5 py-6">
        <div>
          <h1 id="titulo-da-sugestao">
            {sugestao
              ? `Próxima atracação: ${sugestao.navio} no ${sugestao.berco}`
              : 'Nenhuma atracação possível agora'}
          </h1>
          <p className="mt-1.5 max-w-prose text-suave">{explicacao(painel, sugerido)}</p>
        </div>
        {podeOperar && (
          <div className="flex flex-wrap gap-3">
            {sugestao && (
              <Botao ocupado={ocupado} onClick={aoAtracar}>
                Atracar {sugestao.navio}
              </Botao>
            )}
            <Botao variante="secundario" disabled={!haNavioAtracado} onClick={aoAvancarTurno}>
              Avançar turno
            </Botao>
          </div>
        )}
      </div>
    </section>
  )
}

function explicacao(painel: Painel, sugerido?: EscalaNaFila): string {
  const { sugestao, fila, bercos, clima, mare } = painel
  if (sugestao) {
    const frases = [`Política em uso: ${POLITICAS[sugestao.politica].nome.toLowerCase()}.`]
    if (mare && sugerido) {
      const folga = mare.profundidade_disponivel_m - sugerido.calado_m
      frases.push(`Sobram ${metros(folga)} de água sob a quilha.`)
    }
    if (!mare) frases.push('Sem previsão de maré: confira a profundidade antes de atracar.')
    if (!clima) frases.push('Sem previsão do tempo: confira o vento e a chuva antes de atracar.')
    return frases.join(' ')
  }
  if (bercos.length === 0) return 'Este porto ainda não tem berços cadastrados.'
  if (fila.length === 0) return 'A fila está vazia.'
  if (bercos.every((berco) => berco.escala || berco.em_manutencao)) {
    return 'Não há berço livre: é preciso liberar um berço ou avançar o turno.'
  }
  return 'Os navios da fila não cabem nos berços livres ou esperam outra condição de clima ou maré.'
}
