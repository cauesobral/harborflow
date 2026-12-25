import { t } from 'i18next'
import type { EscalaNaFila, Painel } from '@/api/cliente'
import { usePodeOperar } from '@/app/porto'
import { Botao } from '@/componentes/Botao'
import { metros, nomeDaPolitica, nomeDoBerco } from '@/componentes/formatos'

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
              ? t('sugestao.titulo', { navio: sugestao.navio, berco: nomeDoBerco(sugestao.berco) })
              : t('sugestao.nenhuma')}
          </h1>
          <p className="mt-1.5 max-w-prose text-suave">{explicacao(painel, sugerido)}</p>
        </div>
        {podeOperar && sugerido && (
          <Botao onClick={() => aoAtracar(sugerido)}>
            {t('sugestao.atracar', { navio: sugerido.navio.nome })}
          </Botao>
        )}
      </div>
    </section>
  )
}

function explicacao(painel: Painel, sugerido?: EscalaNaFila): string {
  const { sugestao, fila, bercos, clima, mare } = painel
  if (sugestao) {
    const frases = [
      t('sugestao.politica', { politica: nomeDaPolitica(sugestao.politica).toLowerCase() }),
    ]
    if (mare && sugerido?.calado_m) {
      const folga = mare.profundidade_disponivel_m - sugerido.calado_m
      frases.push(t('sugestao.folga', { folga: metros(folga) }))
    }
    if (!mare) frases.push(t('sugestao.semMare'))
    if (!clima) frases.push(t('sugestao.semClima'))
    return frases.join(' ')
  }
  if (bercos.length === 0) return t('sugestao.semBercos')
  if (fila.length === 0) return t('geral.filaVazia')
  if (bercos.every((berco) => berco.escala || berco.ocupado_por || berco.em_manutencao)) {
    return t('sugestao.semBercoLivre')
  }
  return t('sugestao.nenhumServe')
}
