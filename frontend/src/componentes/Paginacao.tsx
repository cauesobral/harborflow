import { keepPreviousData, type QueryKey, useQuery } from '@tanstack/react-query'
import { t } from 'i18next'
import { type ReactNode, useState } from 'react'
import { Botao } from './Botao'
import { Consulta, Vazio } from './Estados'

export const POR_PAGINA = 20

type Props<T> = {
  chave: QueryKey
  buscar: (pagina: { pagina: number; limite: number }) => Promise<T[]>
  vazio: string
  children: (itens: T[]) => ReactNode
}

/** A API não informa o total: há próxima página enquanto a atual vier cheia. */
export function ListaPaginada<T>({ chave, buscar, vazio, children }: Props<T>) {
  const [pagina, setPagina] = useState(1)
  const consulta = useQuery({
    queryKey: [...chave, pagina],
    queryFn: () => buscar({ pagina, limite: POR_PAGINA }),
    placeholderData: keepPreviousData,
  })
  return (
    <Consulta consulta={consulta}>
      {(itens) => (
        <>
          {itens.length > 0 ? (
            children(itens)
          ) : (
            <Vazio>{pagina === 1 ? vazio : t('paginacao.fim')}</Vazio>
          )}
          <Paginas
            pagina={pagina}
            haProxima={itens.length === POR_PAGINA}
            carregando={consulta.isPlaceholderData}
            aoMudar={setPagina}
          />
        </>
      )}
    </Consulta>
  )
}

/** Botões de página. Some quando tudo cabe em uma só. */
export function Paginas({
  pagina,
  haProxima,
  carregando,
  aoMudar,
}: {
  pagina: number
  haProxima: boolean
  carregando: boolean
  aoMudar: (pagina: number) => void
}) {
  if (pagina === 1 && !haProxima) return null
  return (
    <nav aria-label={t('paginacao.paginas')} className="mt-5 flex items-center gap-4">
      <Botao variante="secundario" disabled={pagina === 1} onClick={() => aoMudar(pagina - 1)}>
        {t('paginacao.anterior')}
      </Botao>
      <span>{t('paginacao.pagina', { numero: pagina })}</span>
      <Botao
        variante="secundario"
        disabled={!haProxima || carregando}
        onClick={() => aoMudar(pagina + 1)}
      >
        {t('paginacao.proxima')}
      </Botao>
    </nav>
  )
}
