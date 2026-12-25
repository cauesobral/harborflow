import { t } from 'i18next'
import type { Escala } from '@/api/cliente'
import { horas } from '@/componentes/formatos'

/** Aviso de que a chegada prevista já passou sem o navio chegar. */
export function Atraso({ atraso_da_chegada_h: atraso }: Pick<Escala, 'atraso_da_chegada_h'>) {
  if (atraso === null) return null
  return (
    <strong className="block font-semibold text-erro text-sm">
      {t('navios.atrasado', { tempo: horas(atraso) })}
    </strong>
  )
}
