import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { api, ler } from '@/api/cliente'
import type { components } from '@/api/tipos.gerados'
import { Botao } from '@/componentes/Botao'
import { Carregando } from '@/componentes/Estados'
import { momento } from '@/componentes/formatos'
import { useTitulo } from '@/componentes/useTitulo'

type Situacao = components['schemas']['SituacaoSaida']
type Componente = components['schemas']['Componente']
type Estado = components['schemas']['Estado']

const ESTILO_DO_LINK = 'font-medium underline underline-offset-4 hover:text-laranja'
const VERIFICACOES = 'https://github.com/cauesobral/harborflow/actions/workflows/vigia.yml'

const GERAL: Partial<Record<Estado, { titulo: string; explicacao: string }>> = {
  OPERANDO: {
    titulo: 'Tudo funcionando',
    explicacao: 'Todas as partes do HarborFlow estão no ar.',
  },
  INSTAVEL: {
    titulo: 'Funcionando com limitações',
    explicacao: 'Você pode usar o site, mas uma parte dele está com problema.',
  },
  FORA_DO_AR: {
    titulo: 'Fora do ar',
    explicacao: 'O site não consegue ler nem gravar dados agora. Tente de novo em alguns minutos.',
  },
}

const COMPONENTES: Record<Componente, { nome: string; papel: string }> = {
  BANCO: { nome: 'Banco de dados', papel: 'Guarda os navios, os berços e as contas.' },
  PREVISAO: {
    nome: 'Clima e maré',
    papel: 'Previsão da Open-Meteo, usada para avaliar os riscos.',
  },
  NAVIOS_ANUNCIADOS: {
    nome: 'Navios anunciados',
    papel: 'Listas publicadas pelos portos de Santos e de Paranaguá.',
  },
  RELATORIOS: { nome: 'Relatórios', papel: 'Fila que gera as planilhas do histórico.' },
}

const ESTADOS: Record<Estado, { nome: string; marca: string }> = {
  OPERANDO: { nome: 'Funcionando', marca: 'bg-agua-funda' },
  INSTAVEL: { nome: 'Com limitações', marca: 'bg-laranja' },
  FORA_DO_AR: { nome: 'Fora do ar', marca: 'bg-erro' },
  DESLIGADO: { nome: 'Desligado', marca: 'border-2 border-suave' },
  NAO_VERIFICADO: { nome: 'Sem informação', marca: 'border-2 border-suave' },
}

/** Aberta a todos, para que se possa consultá-la mesmo sem conseguir entrar. */
export function PaginaDeStatus() {
  useTitulo('Status')
  const { data, isError, isPending, isFetching, refetch } = useQuery({
    queryKey: ['situacao'],
    queryFn: () => ler(api.GET('/api/v1/situacao')),
    refetchInterval: 60_000,
    staleTime: 0,
  })
  return (
    <main className="mx-auto grid max-w-3xl gap-8 px-5 pt-6 pb-16 leading-relaxed">
      <header>
        <Link to="/" className="inline-block">
          <img src="/logo.svg" alt="HarborFlow, ir ao início" className="h-16" />
        </Link>
        <h1 className="mt-6">Status do HarborFlow</h1>
      </header>
      {isPending && <Carregando />}
      {/* Sem resposta, a última situação conhecida já não vale */}
      {isError && (
        <Resumo estado="FORA_DO_AR">
          <p>O site abriu, mas o servidor não respondeu. Tente de novo em alguns minutos.</p>
          <Botao
            variante="secundario"
            className="mt-3"
            ocupado={isFetching}
            onClick={() => refetch()}
          >
            Tentar de novo
          </Botao>
        </Resumo>
      )}
      {data && !isError && <Detalhes situacao={data} />}
      <p className="border-linha border-t pt-4 text-suave">
        Além desta página, uma verificação automática abre o site de fora várias vezes por dia.{' '}
        <a href={VERIFICACOES} className={ESTILO_DO_LINK}>
          Ver o histórico no GitHub
        </a>
      </p>
    </main>
  )
}

function Detalhes({ situacao }: { situacao: Situacao }) {
  return (
    <>
      <Resumo estado={situacao.estado}>
        <p>{GERAL[situacao.estado]?.explicacao}</p>
        <p className="text-suave">Verificado em {momento(situacao.verificada_em)}.</p>
      </Resumo>
      <section>
        <h2 className="mb-3">Partes do sistema</h2>
        <ul>
          {situacao.componentes.map(({ componente, estado, atualizado_em }) => (
            <li
              key={componente}
              className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 border-linha border-t py-4"
            >
              <div>
                <h3 className="text-lg">{COMPONENTES[componente].nome}</h3>
                <p className="text-suave">{COMPONENTES[componente].papel}</p>
                {atualizado_em && (
                  <p className="text-sm text-suave">Dados de {momento(atualizado_em)}</p>
                )}
              </div>
              <p className="flex items-center gap-2 font-medium">
                <Marca estado={estado} />
                {ESTADOS[estado].nome}
              </p>
            </li>
          ))}
        </ul>
      </section>
    </>
  )
}

function Resumo({ estado, children }: { estado: Estado; children: ReactNode }) {
  return (
    <section role="status" className="rounded-md bg-creme p-5">
      <h2 className="mb-1 flex items-center gap-3">
        <Marca estado={estado} />
        {GERAL[estado]?.titulo}
      </h2>
      {children}
    </section>
  )
}

function Marca({ estado }: { estado: Estado }) {
  return (
    <span aria-hidden="true" className={`size-3 shrink-0 rounded-full ${ESTADOS[estado].marca}`} />
  )
}
