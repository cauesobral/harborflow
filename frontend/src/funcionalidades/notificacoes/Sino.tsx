import { t } from 'i18next'
import { useEffect, useId } from 'react'
import type { Porto, Usuario } from '@/api/cliente'
import { usePainelSuspenso } from '@/componentes/usePainelSuspenso'
import {
  estaPendente,
  useAcordarConsumidor,
  useMarcarVistos,
  useRelatorios,
} from '@/funcionalidades/relatorios/consultas'
import { ListaDeRelatorios } from '@/funcionalidades/relatorios/ListaDeRelatorios'
import { idsDosAlertas, useAlertas, useAlertasVistos } from './consultas'
import { ListaDeAlertas } from './ListaDeAlertas'

/** Notificações do cabeçalho: os alertas do porto e os relatórios que ficaram prontos. */
export function Sino({ porto, usuario }: { porto: Porto; usuario: Usuario }) {
  const id = useId()
  const { raiz, botao, aberto, setAberto } = usePainelSuspenso<HTMLDivElement>()

  const alertas = useAlertas(porto.id)
  const { vistos, marcar } = useAlertasVistos(usuario.id)
  const alertasNovos = alertas.data
    ? idsDosAlertas(alertas.data).filter((alerta) => !(alerta in vistos))
    : []

  const { data } = useRelatorios(usuario)
  const temRelatorios = data?.disponivel ?? false
  const relatorios = data?.relatorios ?? []
  const prontos = relatorios.filter((r) => !estaPendente(r) && !r.visto).map((r) => r.id)
  const { mutate: marcarRelatorios } = useMarcarVistos()
  useAcordarConsumidor(relatorios)

  // Também marca o que aparecer com a lista aberta
  const alertasParaMarcar = aberto ? alertasNovos.join() : ''
  useEffect(() => {
    if (alertasParaMarcar) marcar(alertasParaMarcar.split(','))
  }, [alertasParaMarcar, marcar])
  const relatoriosParaMarcar = aberto ? prontos.join() : ''
  useEffect(() => {
    if (relatoriosParaMarcar) marcarRelatorios(relatoriosParaMarcar.split(','))
  }, [relatoriosParaMarcar, marcarRelatorios])

  const novos = alertasNovos.length + prontos.length
  return (
    <div ref={raiz} className="relative">
      <button
        ref={botao}
        type="button"
        aria-label={rotulo(novos)}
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
        {novos > 0 && (
          <span
            aria-hidden="true"
            // Em árabe, o "9+" viraria "+9"
            dir="ltr"
            className="absolute top-0.5 end-0.5 grid h-5 min-w-5 place-items-center rounded-full bg-erro px-1 font-semibold text-white text-xs"
          >
            {quantos(novos)}
          </span>
        )}
      </button>
      {aberto && (
        <section
          id={id}
          aria-label={t('notificacoes.titulo')}
          className="fixed inset-x-4 z-20 mt-1 max-h-[75vh] overflow-y-auto rounded-md border border-linha bg-white p-4 text-tinta shadow-lg sm:absolute sm:inset-x-auto sm:end-0 sm:w-104"
        >
          <h2 className="mb-2 text-xl">{t('notificacoes.alertasDo', { porto: porto.nome })}</h2>
          {alertas.data ? (
            <ListaDeAlertas
              alertas={alertas.data}
              porto={porto}
              aoNavegar={() => setAberto(false)}
            />
          ) : (
            <p className="text-suave">
              {alertas.isError ? t('notificacoes.falhou') : t('notificacoes.buscando')}
            </p>
          )}
          {temRelatorios && (
            <>
              <h2 className="mt-4 mb-2 text-xl">{t('relatorios.titulo')}</h2>
              <ListaDeRelatorios
                relatorios={relatorios}
                visitante={usuario.perfil === 'VISITANTE'}
              />
            </>
          )}
        </section>
      )}
    </div>
  )
}

function rotulo(novos: number): string {
  if (novos === 0) return t('notificacoes.titulo')
  return t('notificacoes.novas', { count: novos, quantas: quantos(novos) })
}

const quantos = (novos: number) => (novos > 9 ? '9+' : String(novos))
