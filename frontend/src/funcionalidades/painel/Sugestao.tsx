import { t } from 'i18next'
import { Trans } from 'react-i18next'
import type { EscalaNaFila, Impedimento, Painel } from '@/api/cliente'
import { usePodeOperar } from '@/app/porto'
import { Botao } from '@/componentes/Botao'
import { enumerar, metros, nomeDaPolitica, nomeDoBerco } from '@/componentes/formatos'

type Props = {
  painel: Painel
  sugerido?: EscalaNaFila
  aoAtracar: (escala: EscalaNaFila) => void
}

export function Sugestao({ painel, sugerido, aoAtracar }: Props) {
  const podeOperar = usePodeOperar()
  const { sugestao } = painel
  const texto = explicacao(painel, sugerido)
  return (
    <section aria-labelledby="titulo-da-sugestao" className="bg-creme">
      <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4 px-5 py-6">
        <div>
          <h1 id="titulo-da-sugestao">
            {sugestao
              ? t('sugestao.titulo', { navio: sugestao.navio, berco: nomeDoBerco(sugestao.berco) })
              : t('sugestao.nenhuma')}
          </h1>
          {texto && <p className="mt-1.5 max-w-prose text-suave">{texto}</p>}
          {painel.sem_sugestao && (
            <SemSugestao explicacao={painel.sem_sugestao} total={painel.fila.length} />
          )}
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

/** O que os portos nem sempre publicam e alguém precisa informar. */
const A_INFORMAR: Impedimento[] = ['ANUENCIAS', 'CAPACIDADE', 'COMPRIMENTO', 'CALADO']

const nomeDoImpedimento = (tipo: Impedimento) => t(`sugestao.impedimentos.${tipo}`)

function SemSugestao({
  explicacao: { impedimentos, mais_perto },
  total,
}: {
  explicacao: NonNullable<Painel['sem_sugestao']>
  total: number
}) {
  const lista = impedimentos.map(({ tipo, navios }) =>
    t('sugestao.impedimento', { motivo: nomeDoImpedimento(tipo), total: navios }),
  )
  return (
    <div className="mt-1.5 grid max-w-prose gap-1.5 text-suave">
      <p>{t('sugestao.oQueImpede', { total, lista: enumerar(lista) })}</p>
      {mais_perto && (
        <p>
          <Trans
            i18nKey="sugestao.maisPerto"
            values={{
              navio: mais_perto.navio,
              faltas: enumerar(mais_perto.faltas.map(nomeDoImpedimento)),
            }}
            components={{ forte: <strong className="font-semibold text-tinta" /> }}
          />{' '}
          {mais_perto.berco && t('sugestao.bercoLivre', { berco: nomeDoBerco(mais_perto.berco) })}
        </p>
      )}
      {impedimentos.some(({ tipo }) => A_INFORMAR.includes(tipo)) && (
        <p>{t('sugestao.informadoPeloOperador')}</p>
      )}
    </div>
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
  return ''
}
