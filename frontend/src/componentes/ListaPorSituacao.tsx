import { t } from 'i18next'
import { type ReactNode, useRef, useState } from 'react'
import { AbasDeEscolha } from './AbasDeEscolha'
import { Vazio } from './Estados'
import { POR_PAGINA, Paginas } from './Paginacao'

type Situacao<T> = {
  id: string
  nome: string
  itens: T[]
  vazio: string
  tabela: (itens: T[]) => ReactNode
}

type Props<T> = {
  legenda: string
  situacoes: Situacao<T>[]
  nomeDoNavio: (item: T) => string
}

/** Uma aba por situação, com busca pelo nome do navio e poucas linhas por página. */
export function ListaPorSituacao<T>({ legenda, situacoes, nomeDoNavio }: Props<T>) {
  const [escolhida, setEscolhida] = useState<string>()
  const [busca, setBusca] = useState('')
  const [pagina, setPagina] = useState(1)
  const topo = useRef<HTMLDivElement>(null)

  const procurado = semAcentos(busca.trim())
  const abas = situacoes.map((situacao) => ({
    ...situacao,
    itens: situacao.itens.filter((item) => semAcentos(nomeDoNavio(item)).includes(procurado)),
  }))
  const comNavios = abas.find((aba) => aba.itens.length > 0)
  const pedida = abas.find((aba) => aba.id === escolhida)
  // A busca leva à aba onde o navio está; sem ela, uma aba escolhida continua aberta mesmo vazia
  const aberta = (pedida && (pedida.itens.length > 0 || !procurado) ? pedida : comNavios) ?? abas[0]
  if (!aberta) return null

  const total = aberta.itens.length
  // A lista encolhe quando um navio muda de situação, e a última página pode deixar de existir
  const atual = Math.min(pagina, Math.max(Math.ceil(total / POR_PAGINA), 1))
  const inicio = (atual - 1) * POR_PAGINA

  return (
    <div ref={topo} className="scroll-mt-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <AbasDeEscolha
          legenda={legenda}
          escolhida={aberta.id}
          opcoes={abas.map(({ id, nome, itens }) => ({ id, nome: `${nome} (${itens.length})` }))}
          aoEscolher={(id) => {
            setEscolhida(id)
            setPagina(1)
          }}
        />
        <input
          type="search"
          aria-label={t('lista.buscarNavio')}
          placeholder={t('lista.buscarNavio')}
          value={busca}
          onChange={(e) => {
            setBusca(e.target.value)
            setPagina(1)
          }}
          className="min-h-11 w-full rounded-md border-[1.5px] border-suave bg-white px-3 placeholder:text-suave sm:w-80"
        />
      </div>
      <section aria-label={aberta.nome}>
        {total > 0 ? (
          aberta.tabela(aberta.itens.slice(inicio, inicio + POR_PAGINA))
        ) : (
          <Vazio>{procurado ? t('lista.nenhumComEsseNome') : aberta.vazio}</Vazio>
        )}
      </section>
      <Paginas
        pagina={atual}
        haProxima={inicio + POR_PAGINA < total}
        total={total}
        aoMudar={(nova) => {
          setPagina(nova)
          topo.current?.scrollIntoView?.()
        }}
      />
    </div>
  )
}

const semAcentos = (texto: string) =>
  texto
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()
