import { t } from 'i18next'
import type { Porto } from '@/api/cliente'
import { momento } from '@/componentes/formatos'
import { useImportacao } from './consultas'

/** De quando é a situação publicada pelo porto. Some nos portos que não têm uma lista. */
export function EstadoDaImportacao({ porto }: { porto: Porto }) {
  const { data, isPending, isError } = useImportacao(porto.id)
  if (isPending) return <Aviso>{t('importacao.buscando')}</Aviso>
  if (!isError && !data?.disponivel) return null
  const { atualizada_em, falhou } = data ?? {}
  if (!atualizada_em) {
    return <Aviso>{t('importacao.semLeitura')}</Aviso>
  }
  return (
    <Aviso>
      {falhou
        ? t('importacao.foraDoAr', { momento: momento(atualizada_em) })
        : t('importacao.emDia', { porto: porto.nome, momento: momento(atualizada_em) })}
    </Aviso>
  )
}

function Aviso({ children }: { children: string }) {
  return (
    <p role="status" className="mb-4 text-suave">
      {children}
    </p>
  )
}
