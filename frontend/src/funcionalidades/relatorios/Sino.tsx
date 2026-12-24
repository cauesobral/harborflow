import { useEffect, useId } from 'react'
import type { Relatorio } from '@/api/cliente'
import { dia } from '@/componentes/formatos'
import { usePainelSuspenso } from '@/componentes/usePainelSuspenso'
import { estaPendente, useAcordarConsumidor, useMarcarVistos, useRelatorios } from './consultas'

/** Notificações do cabeçalho: os relatórios que ficaram prontos, para baixar. */
export function Sino({ visitante }: { visitante: boolean }) {
  const id = useId()
  const { raiz, botao, aberto, setAberto } = usePainelSuspenso<HTMLDivElement>()
  const { data } = useRelatorios()
  const relatorios = data?.relatorios ?? []
  const novos = relatorios.filter((r) => !estaPendente(r) && !r.visto).map((r) => r.id)
  const { mutate: marcarVistos } = useMarcarVistos()
  useAcordarConsumidor(relatorios)

  // Também marca o que ficar pronto com a lista aberta
  const paraMarcar = aberto ? novos.join() : ''
  useEffect(() => {
    if (paraMarcar) marcarVistos(paraMarcar.split(','))
  }, [paraMarcar, marcarVistos])

  if (!data?.disponivel) return null
  return (
    <div ref={raiz} className="relative">
      <button
        ref={botao}
        type="button"
        aria-label={rotulo(novos.length)}
        aria-expanded={aberto}
        aria-controls={aberto ? id : undefined}
        onClick={() => setAberto(!aberto)}
        className="relative grid size-11 place-items-center rounded-md text-tinta hover:bg-creme"
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          className="size-6 fill-none stroke-2 stroke-current"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M6 9a6 6 0 0 1 12 0c0 6 2.5 7 2.5 8h-17c0-1 2.5-2 2.5-8M10 20.5a2.2 2.2 0 0 0 4 0"
          />
        </svg>
        {novos.length > 0 && (
          <span
            aria-hidden="true"
            className="absolute top-0.5 right-0.5 grid h-5 min-w-5 place-items-center rounded-full bg-erro px-1 font-semibold text-white text-xs"
          >
            {novos.length}
          </span>
        )}
      </button>
      {aberto && (
        <section
          id={id}
          aria-label="Notificações"
          className="fixed inset-x-4 z-20 mt-1 rounded-md border border-linha bg-white p-4 text-tinta shadow-lg sm:absolute sm:inset-x-auto sm:right-0 sm:w-88"
        >
          <h2 className="mb-2 text-xl">Relatórios</h2>
          {relatorios.length === 0 ? (
            <p className="text-suave">Nenhum relatório. Peça um na tela Histórico.</p>
          ) : (
            <>
              <ul className="max-h-80 overflow-y-auto p-1">
                {relatorios.map((relatorio) => (
                  <Item key={relatorio.id} relatorio={relatorio} />
                ))}
              </ul>
              <p className="mt-2 text-sm text-suave">
                {visitante
                  ? 'Só você os vê, até sair da demonstração.'
                  : 'Ficam disponíveis por 7 dias.'}
              </p>
            </>
          )}
        </section>
      )}
    </div>
  )
}

function rotulo(novos: number): string {
  if (novos === 0) return 'Notificações'
  return novos === 1 ? 'Notificações, 1 nova' : `Notificações, ${novos} novas`
}

function Item({ relatorio }: { relatorio: Relatorio }) {
  const { id, porto_nome, de, ate, situacao, navios, motivo_da_falha } = relatorio
  const periodo = `${dia(de)} a ${dia(ate)}`
  return (
    <li className="border-linha border-t py-2.5">
      <strong className="block font-semibold">{porto_nome}</strong>
      <span className="block text-sm text-suave">Chegadas de {periodo}</span>
      {estaPendente(relatorio) && (situacao === 'NA_FILA' ? 'Na fila…' : 'Gerando…')}
      {situacao === 'FALHOU' && <span className="text-erro">{motivo_da_falha}</span>}
      {situacao === 'PRONTO' && (
        <a
          href={`/api/v1/relatorios/${id}/arquivo`}
          download
          className="inline-flex min-h-9 items-center font-semibold text-agua-funda underline"
        >
          Baixar planilha ({navios === 1 ? '1 navio' : `${navios?.toLocaleString('pt-BR')} navios`})
          <span className="sr-only">
            : {porto_nome}, {periodo}
          </span>
        </a>
      )}
    </li>
  )
}
