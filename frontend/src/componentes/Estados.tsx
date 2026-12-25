import type { UseQueryResult } from '@tanstack/react-query'
import { t } from 'i18next'
import type { ReactNode } from 'react'
import { Botao } from './Botao'

export function Carregando() {
  return (
    <p role="status" className="py-10 text-suave">
      {t('estados.carregando')}
    </p>
  )
}

export function Vazio({ children }: { children: ReactNode }) {
  return <p className="border-linha border-t py-8 text-suave">{children}</p>
}

/** Resolve carregamento e erro de uma consulta. Dados antigos continuam na tela se a recarga falhar. */
export function Consulta<T>({
  consulta,
  children,
}: {
  consulta: UseQueryResult<T, Error>
  children: (dados: T) => ReactNode
}) {
  if (consulta.data !== undefined) {
    return (
      <>
        {consulta.isError && (
          <p role="alert" className="py-2 font-medium text-erro">
            {t('estados.desatualizados')}
          </p>
        )}
        {children(consulta.data)}
      </>
    )
  }
  if (consulta.isError) {
    return (
      <div role="alert" className="grid justify-items-start gap-3 py-10">
        <p className="font-medium text-erro">{consulta.error.message}</p>
        <Botao variante="secundario" onClick={() => consulta.refetch()}>
          {t('geral.tentarDeNovo')}
        </Botao>
      </div>
    )
  }
  return <Carregando />
}
