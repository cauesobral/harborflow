import { t } from 'i18next'
import type { Berco, EscalaNaFila, Painel } from '@/api/cliente'
import { nomeDoBerco } from '@/componentes/formatos'
import { type AoRegistrar, estaLivre, ProximoPasso, SituacaoDoBerco } from './berco'

type Props = {
  bercos: Berco[]
  sugestao: Painel['sugestao']
  sugerido?: EscalaNaFila
  aoRegistrar: AoRegistrar
}

/** Os mesmos berços do desenho, todos visíveis sem rolar para o lado. */
export function GradeDosBercos({ bercos, sugestao, sugerido, aoRegistrar }: Props) {
  return (
    <ol
      aria-label={t('cais.grade')}
      className="grid grid-cols-2 gap-2 px-5 pb-5 sm:grid-cols-[repeat(auto-fill,minmax(11rem,1fr))]"
    >
      {bercos.map((berco) => {
        const previsto = sugestao?.berco_id === berco.id ? sugerido : undefined
        return (
          <li
            key={berco.id}
            className={`flex min-w-0 flex-col items-start rounded-md px-3 py-2.5 ${
              previsto
                ? 'bg-white outline-2 outline-laranja outline-dashed -outline-offset-2'
                : estaLivre(berco)
                  ? 'bg-agua'
                  : 'bg-white ring-1 ring-linha ring-inset'
            }`}
          >
            <span className="font-semibold font-titulo first-letter:uppercase">
              {nomeDoBerco(berco.identificador)}
            </span>
            <SituacaoDoBerco berco={berco} previsto={previsto} />
            {berco.escala && (
              <ProximoPasso escala={berco.escala} aoRegistrar={aoRegistrar} className="mt-2" />
            )}
          </li>
        )
      })}
    </ol>
  )
}
