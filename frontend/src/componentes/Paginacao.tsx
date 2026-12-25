import { keepPreviousData, type QueryKey, useQuery } from '@tanstack/react-query'
import { t } from 'i18next'
import { type ReactNode, useRef, useState } from 'react'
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

/** Divide em páginas uma lista que já está inteira no navegador. */
export function EmPaginas<T>({
  itens,
  children,
}: {
  itens: T[]
  children: (visiveis: T[]) => ReactNode
}) {
  const [pagina, setPagina] = useState(1)
  const topo = useRef<HTMLDivElement>(null)
  // A lista pode encolher com a tela aberta, e a página em que se estava deixar de existir
  const atual = Math.min(pagina, Math.max(Math.ceil(itens.length / POR_PAGINA), 1))
  const inicio = (atual - 1) * POR_PAGINA
  return (
    <div ref={topo} className="scroll-mt-20">
      {children(itens.slice(inicio, inicio + POR_PAGINA))}
      <Paginas
        pagina={atual}
        haProxima={inicio + POR_PAGINA < itens.length}
        total={itens.length}
        aoMudar={(nova) => {
          setPagina(nova)
          topo.current?.scrollIntoView?.()
        }}
      />
    </div>
  )
}

/** Botões de página. Some quando tudo cabe em uma só. */
export function Paginas({
  pagina,
  haProxima,
  carregando = false,
  total,
  aoMudar,
}: {
  pagina: number
  haProxima: boolean
  carregando?: boolean
  /** Quando se sabe quantos itens há, diz quais estão na tela. */
  total?: number
  aoMudar: (pagina: number) => void
}) {
  if (pagina === 1 && !haProxima) return null
  return (
    <nav aria-label={t('paginacao.paginas')} className="mt-5 flex items-center gap-4">
      <Botao variante="secundario" disabled={pagina === 1} onClick={() => aoMudar(pagina - 1)}>
        {t('paginacao.anterior')}
      </Botao>
      <span>
        {total === undefined
          ? t('paginacao.pagina', { numero: pagina })
          : t('paginacao.intervalo', {
              primeiro: (pagina - 1) * POR_PAGINA + 1,
              ultimo: Math.min(pagina * POR_PAGINA, total),
              total,
            })}
      </span>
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
