import { useQuery } from '@tanstack/react-query'
import { t } from 'i18next'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { api, ler } from '@/api/cliente'
import type { components } from '@/api/tipos.gerados'
import { Botao } from '@/componentes/Botao'
import { Carregando } from '@/componentes/Estados'
import { momento } from '@/componentes/formatos'
import { useTitulo } from '@/componentes/useTitulo'
import { SeletorDeIdioma } from '@/idiomas/SeletorDeIdioma'

type Situacao = components['schemas']['SituacaoSaida']
type Estado = components['schemas']['Estado']

const ESTILO_DO_LINK = 'font-medium underline underline-offset-4 hover:text-laranja'
const VERIFICACOES = 'https://github.com/cauesobral/harborflow/actions/workflows/vigia.yml'

const MARCAS: Record<Estado, string> = {
  OPERANDO: 'bg-agua-funda',
  INSTAVEL: 'bg-laranja',
  FORA_DO_AR: 'bg-erro',
  DESLIGADO: 'border-2 border-suave',
  NAO_VERIFICADO: 'border-2 border-suave',
}

/** Só estes três valem para o sistema inteiro; os outros são de uma parte dele. */
const temResumo = (estado: Estado) =>
  estado === 'OPERANDO' || estado === 'INSTAVEL' || estado === 'FORA_DO_AR'

/** Aberta a todos, para que se possa consultá-la mesmo sem conseguir entrar. */
export function PaginaDeStatus() {
  useTitulo(t('historico.status'))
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
          <img src="/logo.svg" alt={t('geral.irAoInicio')} className="h-16" />
        </Link>
        <h1 className="mt-6">{t('status.titulo')}</h1>
      </header>
      {isPending && <Carregando />}
      {/* Sem resposta, a última situação conhecida já não vale */}
      {isError && (
        <Resumo estado="FORA_DO_AR">
          <p>{t('status.semResposta')}</p>
          <Botao
            variante="secundario"
            className="mt-3"
            ocupado={isFetching}
            onClick={() => refetch()}
          >
            {t('geral.tentarDeNovo')}
          </Botao>
        </Resumo>
      )}
      {data && !isError && <Detalhes situacao={data} />}
      <p className="border-linha border-t pt-4 text-suave">
        {t('status.verificacao')}{' '}
        <a href={VERIFICACOES} className={ESTILO_DO_LINK}>
          {t('status.verHistorico')}
        </a>
      </p>
      <SeletorDeIdioma lugar="rodape" />
    </main>
  )
}

function Detalhes({ situacao }: { situacao: Situacao }) {
  return (
    <>
      <Resumo estado={situacao.estado}>
        <p>{temResumo(situacao.estado) && t(`status.geral.${situacao.estado}.explicacao`)}</p>
        <p className="text-suave">
          {t('status.verificadoEm', { momento: momento(situacao.verificada_em) })}
        </p>
      </Resumo>
      <section>
        <h2 className="mb-3">{t('status.partes')}</h2>
        <ul>
          {situacao.componentes.map(({ componente, estado, atualizado_em }) => (
            <li
              key={componente}
              className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 border-linha border-t py-4"
            >
              <div>
                <h3 className="text-lg">{t(`status.componentes.${componente}.nome`)}</h3>
                <p className="text-suave">{t(`status.componentes.${componente}.papel`)}</p>
                {atualizado_em && (
                  <p className="text-sm text-suave">
                    {t('status.dadosDe', { momento: momento(atualizado_em) })}
                  </p>
                )}
              </div>
              <p className="flex items-center gap-2 font-medium">
                <Marca estado={estado} />
                {t(`status.estados.${estado}`)}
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
        {temResumo(estado) && t(`status.geral.${estado}.titulo`)}
      </h2>
      {children}
    </section>
  )
}

function Marca({ estado }: { estado: Estado }) {
  return <span aria-hidden="true" className={`size-3 shrink-0 rounded-full ${MARCAS[estado]}`} />
}
