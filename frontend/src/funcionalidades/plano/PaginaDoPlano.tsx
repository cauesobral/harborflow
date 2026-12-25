import { t } from 'i18next'
import { Link } from 'react-router'
import type { Plano } from '@/api/cliente'
import { usePorto } from '@/app/porto'
import { estiloDeBotao } from '@/componentes/Botao'
import { Consulta, Vazio } from '@/componentes/Estados'
import { enumerar, momento, momentoOuNada } from '@/componentes/formatos'
import { Pagina } from '@/componentes/Pagina'
import { EmPaginas } from '@/componentes/Paginacao'
import { Tabela } from '@/componentes/Tabela'
import { usePlano } from './consultas'
import { LinhaDoTempo } from './LinhaDoTempo'

export function PaginaDoPlano() {
  const { porto } = usePorto()
  const plano = usePlano(porto.id)
  return (
    <Pagina
      titulo={t('plano.titulo')}
      descricao={t('plano.descricao')}
      acao={
        <Link to="simulacao" className={estiloDeBotao()}>
          {t('simulacao.titulo')}
        </Link>
      }
    >
      <Consulta consulta={plano}>{(dados) => <Previsao plano={dados} />}</Consulta>
    </Pagina>
  )
}

/** Um item por motivo, com os navios que ficaram de fora por causa dele. */
function SemBerco({ navios }: { navios: Plano['sem_berco'] }) {
  const motivos = [...new Set(navios.map(({ motivo }) => motivo))]
  return (
    <dl className="mt-1.5 grid gap-2">
      {motivos.map((motivo) => (
        <div key={motivo}>
          <dt className="font-medium">{t(`plano.motivosSemBerco.${motivo}`)}</dt>
          <dd className="text-suave">
            {enumerar(navios.filter((n) => n.motivo === motivo).map((n) => n.navio))}
          </dd>
        </div>
      ))}
    </dl>
  )
}

function Previsao({ plano }: { plano: Plano }) {
  const atracacoes = plano.bercos
    .flatMap(({ identificador, ocupacoes }) =>
      ocupacoes.map((ocupacao) => ({ ...ocupacao, berco: identificador })),
    )
    .sort((a, b) => (a.inicio ?? '').localeCompare(b.inicio ?? ''))
  if (atracacoes.length === 0) {
    return <Vazio>{t('plano.vazio')}</Vazio>
  }
  return (
    <div className="grid grid-cols-1 gap-10">
      <LinhaDoTempo plano={plano} />
      {plano.sem_berco.length > 0 && (
        <section aria-labelledby="sem-berco">
          <h2 id="sem-berco">{t('plano.semBerco', { total: plano.sem_berco.length })}</h2>
          <SemBerco navios={plano.sem_berco} />
        </section>
      )}
      <section aria-labelledby="ordem-prevista">
        <h2 id="ordem-prevista" className="mb-2">
          {t('plano.ordem')}
        </h2>
        <EmPaginas itens={atracacoes}>
          {(visiveis) => (
            <Tabela
              legenda={t('plano.legenda')}
              itens={visiveis}
              nomeDoItem={(o) => o.navio}
              chave={(o) => o.escala_id}
              colunas={[
                { nome: t('geral.navio'), valor: (o) => o.navio },
                { nome: t('geral.berco'), valor: (o) => o.berco, resumo: 'lado' },
                {
                  nome: t('plano.entrada'),
                  valor: (o) =>
                    o.atracado
                      ? momentoOuNada(o.inicio)
                      : t('formatos.estimado', { valor: momentoOuNada(o.inicio) }),
                },
                { nome: t('plano.saida'), valor: (o) => momento(o.fim), resumo: 'lado' },
                {
                  nome: t('geral.situacao'),
                  valor: (o) => (o.atracado ? t('situacoes.ATRACADA') : t('plano.previsto')),
                },
              ]}
            />
          )}
        </EmPaginas>
      </section>
    </div>
  )
}
