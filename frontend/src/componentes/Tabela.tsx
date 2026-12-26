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
  /** Para muitas colunas: só vira tabela a partir de telas maiores que as de um tablet. */
  larga?: boolean
}

// O Tailwind só gera as classes que aparecem inteiras no código
const QUEBRAS = {
  md: {
    tabela: 'md:table',
    cabecalho: 'md:not-sr-only md:table-header-group',
    corpo: 'md:table-row-group',
    linha: 'md:table-row',
    celula: 'md:table-cell md:py-2.5 md:pe-4 md:max-lg:pe-2',
    nomeComBotao: 'max-md:pe-12',
    resumo: 'max-md:text-sm',
    rotulo: 'md:hidden',
    acoes: 'md:table-cell md:whitespace-nowrap md:py-2 md:text-end',
    botao: 'md:hidden',
  },
  lg: {
    tabela: 'lg:table',
    cabecalho: 'lg:not-sr-only lg:table-header-group',
    corpo: 'lg:table-row-group',
    linha: 'lg:table-row',
    celula: 'lg:table-cell lg:py-2.5 lg:pe-4 lg:max-xl:pe-2',
    nomeComBotao: 'max-lg:pe-12',
    resumo: 'max-lg:text-sm',
    rotulo: 'lg:hidden',
    acoes: 'lg:table-cell lg:whitespace-nowrap lg:py-2 lg:text-end',
    botao: 'lg:hidden',
  },
}

/**
 * Tabela no computador. No celular, cada linha vira um bloco com os nomes das colunas; com
 * `resumo`, o bloco começa fechado, só com o essencial.
 */
export function Tabela<T>({ legenda, itens, chave, larga = false, ...linha }: Props<T>) {
  const quebra = QUEBRAS[larga ? 'lg' : 'md']
  return (
    <table className={`block w-full ${quebra.tabela}`}>
      <caption className="sr-only">{legenda}</caption>
      <thead className={`sr-only ${quebra.cabecalho}`}>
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
      <tbody className={`block ${quebra.corpo}`}>
        {itens.map((item) => (
          <Linha key={chave(item)} item={item} quebra={quebra} {...linha} />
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
  quebra,
}: Pick<Props<T>, 'colunas' | 'acoes' | 'nomeDoItem'> & {
  item: T
  quebra: (typeof QUEBRAS)['md']
}) {
  const [aberta, setAberta] = useState(!nomeDoItem)
  return (
    <tr
      data-aberta={aberta || undefined}
      className={`group/linha relative flex flex-wrap gap-x-4 border-linha border-t py-3 ${quebra.linha}`}
    >
      {colunas.map(({ nome, valor, resumo }, i) => (
        <td
          key={nome}
          className={`${quebra.celula} ${
            i === 0
              ? `basis-full font-semibold ${nomeDoItem ? quebra.nomeComBotao : ''}`
              : aberta
                ? 'flex basis-full gap-3'
                : resumo
                  ? `flex gap-1.5 ${quebra.resumo} ${resumo === 'linha' ? 'basis-full' : ''}`
                  : 'hidden'
          }`}
        >
          {i > 0 && (aberta || resumo === 'lado') && (
            <span
              aria-hidden="true"
              className={`shrink-0 text-suave ${quebra.rotulo} ${aberta ? 'w-28' : ''}`}
            >
              {nome}
            </span>
          )}
          <span>{valor(item)}</span>
        </td>
      ))}
      {acoes && (
        <td className={`${aberta ? 'flex' : 'hidden'} basis-full gap-2 pt-2 ${quebra.acoes}`}>
          <span className="inline-flex flex-wrap gap-2 whitespace-nowrap lg:flex-nowrap">
            {acoes(item)}
          </span>
        </td>
      )}
      {nomeDoItem && (
        <td className={`absolute top-1 end-0 ${quebra.botao}`}>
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
