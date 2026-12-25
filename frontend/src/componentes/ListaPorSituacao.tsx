import { t } from 'i18next'
import { type ReactNode, useState } from 'react'
import { AbasDeEscolha } from './AbasDeEscolha'
import { Vazio } from './Estados'
import { EmPaginas } from './Paginacao'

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

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <AbasDeEscolha
          legenda={legenda}
          escolhida={aberta.id}
          opcoes={abas.map(({ id, nome, itens }) => ({ id, nome: `${nome} (${itens.length})` }))}
          aoEscolher={setEscolhida}
        />
        <input
          type="search"
          aria-label={t('lista.buscarNavio')}
          placeholder={t('lista.buscarNavio')}
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
          className="min-h-11 w-full rounded-md border-[1.5px] border-suave bg-white px-3 placeholder:text-suave sm:w-80"
        />
      </div>
      <section aria-label={aberta.nome}>
        {aberta.itens.length > 0 ? (
          <EmPaginas key={`${aberta.id} ${procurado}`} itens={aberta.itens}>
            {aberta.tabela}
          </EmPaginas>
        ) : (
          <Vazio>{procurado ? t('lista.nenhumComEsseNome') : aberta.vazio}</Vazio>
        )}
      </section>
    </div>
  )
}

const semAcentos = (texto: string) =>
  texto
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()
