import { t } from 'i18next'
import { type ReactNode, useState } from 'react'

type Coluna<T> = {
  nome: string
  valor: (item: T) => ReactNode
  /** No celular, aparece também com a linha fechada: em uma linha própria ou ao lado de outras. */
  resumo?: 'linha' | 'lado'
}

type Props<T> = {
  legenda: string
  colunas: Coluna<T>[]
  itens: T[]
  chave: (item: T) => string
  acoes?: (item: T) => ReactNode
  /** Obrigatório com `resumo`: dá nome ao botão que abre a linha no celular. */
  nomeDoItem?: (item: T) => string
}

/**
 * Tabela no computador. No celular, cada linha vira um bloco com os nomes das colunas; com
 * `resumo`, o bloco começa fechado, só com o essencial.
 */
export function Tabela<T>({ legenda, itens, chave, ...linha }: Props<T>) {
  return (
    <table className="block w-full md:table">
      <caption className="sr-only">{legenda}</caption>
      <thead className="sr-only md:not-sr-only md:table-header-group">
        <tr>
          {linha.colunas.map(({ nome }) => (
            <th key={nome} scope="col" className="py-2 pe-4 text-start font-medium text-suave">
              {nome}
            </th>
          ))}
          {linha.acoes && (
            <th scope="col">
              <span className="sr-only">{t('geral.acoes')}</span>
            </th>
          )}
        </tr>
      </thead>
      <tbody className="block md:table-row-group">
        {itens.map((item) => (
          <Linha key={chave(item)} item={item} {...linha} />
        ))}
      </tbody>
    </table>
  )
}

function Linha<T>({
  item,
  colunas,
  acoes,
  nomeDoItem,
}: Pick<Props<T>, 'colunas' | 'acoes' | 'nomeDoItem'> & { item: T }) {
  const [aberta, setAberta] = useState(!nomeDoItem)
  return (
    <tr
      data-aberta={aberta || undefined}
      className="group/linha relative flex flex-wrap gap-x-4 border-linha border-t py-3 md:table-row"
    >
      {colunas.map(({ nome, valor, resumo }, i) => (
        <td
          key={nome}
          className={`md:table-cell md:py-2.5 md:pe-4 md:max-lg:pe-2 ${
            i === 0
              ? `basis-full font-semibold ${nomeDoItem ? 'max-md:pe-12' : ''}`
              : aberta
                ? 'flex basis-full gap-3'
                : resumo
                  ? `flex gap-1.5 max-md:text-sm ${resumo === 'linha' ? 'basis-full' : ''}`
                  : 'hidden'
          }`}
        >
          {i > 0 && (aberta || resumo === 'lado') && (
            <span
              aria-hidden="true"
              className={`shrink-0 text-suave md:hidden ${aberta ? 'w-28' : ''}`}
            >
              {nome}
            </span>
          )}
          <span>{valor(item)}</span>
        </td>
      ))}
      {acoes && (
        <td
          className={`${aberta ? 'flex' : 'hidden'} basis-full gap-2 pt-2 md:table-cell md:whitespace-nowrap md:py-2 md:text-end`}
        >
          <span className="inline-flex flex-wrap gap-2 whitespace-nowrap lg:flex-nowrap">
            {acoes(item)}
          </span>
        </td>
      )}
      {nomeDoItem && (
        <td className="absolute top-1 end-0 md:hidden">
          <button
            type="button"
            aria-expanded={aberta}
            aria-label={t('geral.detalhesDe', { nome: nomeDoItem(item) })}
            onClick={() => setAberta(!aberta)}
            className="grid size-11 place-items-center rounded-md text-suave hover:bg-creme"
          >
            <svg
              aria-hidden="true"
              viewBox="0 0 12 8"
              className={`w-3.5 fill-none stroke-2 stroke-current ${aberta ? 'rotate-180' : ''}`}
            >
              <path strokeLinecap="round" strokeLinejoin="round" d="m1.5 1.5 4.5 4.5 4.5-4.5" />
            </svg>
          </button>
        </td>
      )}
    </tr>
  )
}
