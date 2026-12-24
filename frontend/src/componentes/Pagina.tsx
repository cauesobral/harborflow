import type { ReactNode } from 'react'
import { useTitulo } from './useTitulo'

type Props = { titulo: string; descricao?: string; acao?: ReactNode; children: ReactNode }

export function Pagina({ titulo, descricao, acao, children }: Props) {
  useTitulo(titulo)
  return (
    <div className="mx-auto max-w-7xl px-5 pt-6 pb-12">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1>{titulo}</h1>
          {descricao && <p className="mt-1.5 max-w-prose text-suave">{descricao}</p>}
        </div>
        {acao}
      </div>
      {children}
    </div>
  )
}
