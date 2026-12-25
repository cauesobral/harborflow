import { t } from 'i18next'
import { type ReactNode, useState } from 'react'
import { Link } from 'react-router'
import type { Alertas, Porto } from '@/api/cliente'
import { horas, metros, momento } from '@/componentes/formatos'

const RESUMO = 3

type Props = { alertas: Alertas; porto: Porto; aoNavegar: () => void }

/** Problemas das próximas horas, por tipo. Cada tipo começa resumido aos mais próximos. */
export function ListaDeAlertas({ alertas, porto, aoNavegar }: Props) {
  const { conflitos, calados, chegadas } = alertas
  if (conflitos.length + calados.length + chegadas.length === 0) {
    return <p className="text-suave">{t('alertas.nenhum')}</p>
  }
  const ver = (pagina: string, texto: string) => (
    <Link
      to={`/portos/${porto.id}/${pagina}`}
      onClick={aoNavegar}
      className="inline-flex min-h-9 items-center font-semibold text-agua-funda underline"
    >
      {texto}
    </Link>
  )
  return (
    <>
      <Grupo
        titulo={t('alertas.conflito')}
        itens={conflitos}
        descrever={(c) =>
          t('alertas.descricaoDoConflito', {
            berco: c.berco,
            chegada: momento(c.chegada),
            ocupante: c.ocupante,
            saida: momento(c.ocupante_sai_em),
            espera: horas(c.espera_h),
          })
        }
        link={ver('plano', t('alertas.abrirPlano'))}
      />
      <Grupo
        titulo={t('alertas.calado')}
        itens={calados}
        descrever={descreverCalado}
        link={ver('navios', t('alertas.abrirNavios'))}
      />
      <Grupo
        titulo={t('alertas.chegada')}
        itens={chegadas}
        descrever={descreverChegada}
        link={ver('navios', t('alertas.abrirNavios'))}
      />
    </>
  )
}

function descreverCalado(alerta: Alertas['calados'][number]): string {
  const medidas = { calado: metros(alerta.calado_m), maximo: metros(alerta.maximo_m) }
  if (alerta.limitado_por === 'BERCO') {
    return t('alertas.caladoNoBerco', medidas)
  }
  if (alerta.passa_em) {
    return t('alertas.caladoComHora', { ...medidas, hora: momento(alerta.passa_em) })
  }
  return t('alertas.caladoSemHora', medidas)
}

function descreverChegada(alerta: Alertas['chegadas'][number]): string {
  const { aplicada, arrastados } = alerta
  const mudanca = t(aplicada ? 'alertas.mudou' : 'alertas.diverge', {
    de: momento(alerta.de),
    para: momento(alerta.para),
  })
  if (arrastados === 0) return mudanca
  return `${mudanca} ${t('alertas.arrasta', { count: arrastados })}`
}

function Grupo<Item extends { id: string; navio: string }>({
  titulo,
  itens,
  descrever,
  link,
}: {
  titulo: string
  itens: Item[]
  descrever: (item: Item) => ReactNode
  link: ReactNode
}) {
  const [tudo, setTudo] = useState(false)
  if (itens.length === 0) return null
  return (
    <section aria-label={titulo} className="border-linha border-t py-2.5">
      <h3 className="text-lg">
        {titulo} ({itens.length})
      </h3>
      <ul>
        {itens.slice(0, tudo ? undefined : RESUMO).map((item) => (
          <li key={item.id} className="py-1.5">
            <strong className="block font-semibold">{item.navio}</strong>
            <span className="block text-sm text-suave">{descrever(item)}</span>
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-x-4">
        {itens.length > RESUMO && (
          <button
            type="button"
            aria-expanded={tudo}
            onClick={() => setTudo(!tudo)}
            className="min-h-9 font-semibold text-agua-funda underline"
          >
            {tudo
              ? t('alertas.mostrarMenos')
              : t('alertas.mostrarMais', { total: itens.length - RESUMO })}
          </button>
        )}
        {link}
      </div>
    </section>
  )
}
