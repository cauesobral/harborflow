import { t } from 'i18next'
import type { ReactNode } from 'react'

type Coluna<T> = { nome: string; valor: (item: T) => ReactNode }

type Props<T> = {
  legenda: string
  colunas: Coluna<T>[]
  itens: T[]
  chave: (item: T) => string
  acoes?: (item: T) => ReactNode
}

/** Tabela no computador; no celular, cada linha vira um bloco com os nomes das colunas. */
export function Tabela<T>({ legenda, colunas, itens, chave, acoes }: Props<T>) {
  return (
    <table className="block w-full md:table">
      <caption className="sr-only">{legenda}</caption>
      <thead className="sr-only md:not-sr-only md:table-header-group">
        <tr>
          {colunas.map(({ nome }) => (
            <th key={nome} scope="col" className="py-2 pr-4 text-left font-medium text-suave">
              {nome}
            </th>
          ))}
          {acoes && (
            <th scope="col">
              <span className="sr-only">{t('geral.acoes')}</span>
            </th>
          )}
        </tr>
      </thead>
      <tbody className="block md:table-row-group">
        {itens.map((item) => (
          <tr key={chave(item)} className="block border-linha border-t py-3 md:table-row">
            {colunas.map(({ nome, valor }, i) => (
              <td
                key={nome}
                className={`flex gap-3 md:table-cell md:py-2.5 md:pr-4 ${i === 0 ? 'font-semibold' : ''}`}
              >
                {i > 0 && (
                  <span aria-hidden="true" className="w-28 shrink-0 text-suave md:hidden">
                    {nome}
                  </span>
                )}
                <span>{valor(item)}</span>
              </td>
            ))}
            {acoes && (
              <td className="flex gap-2 pt-2 md:table-cell md:whitespace-nowrap md:py-2 md:text-right">
                <span className="inline-flex flex-wrap gap-2 whitespace-nowrap md:flex-nowrap">
                  {acoes(item)}
                </span>
              </td>
            )}
          </tr>
        ))}
      </tbody>
    </table>
  )
}
