import type { ReactNode } from 'react'

/** Segunda linha de uma célula, menor e mais clara que a informação principal. */
export function Detalhe({ children }: { children: ReactNode }) {
  return <span className="block font-normal text-sm text-suave">{children}</span>
}
