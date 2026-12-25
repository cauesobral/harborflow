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
    return <p className="text-suave">Nenhum problema previsto para as próximas 48 horas.</p>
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
        titulo="Conflito de berço"
        itens={conflitos}
        descrever={(c) => (
          <>
            Chega ao {c.berco} em {momento(c.chegada)}, mas a saída do {c.ocupante} é estimada para{' '}
            {momento(c.ocupante_sai_em)}. Espera estimada: {horas(c.espera_h)}.
          </>
        )}
        link={ver('plano', 'Abrir o plano de berços')}
      />
      <Grupo
        titulo="Calado acima do limite"
        itens={calados}
        descrever={descreverCalado}
        link={ver('navios', 'Abrir os navios')}
      />
      <Grupo
        titulo="Mudança na chegada"
        itens={chegadas}
        descrever={descreverChegada}
        link={ver('navios', 'Abrir os navios')}
      />
    </>
  )
}

function descreverCalado(alerta: Alertas['calados'][number]): string {
  const calado = `Calado de ${metros(alerta.calado_m)}.`
  const maximo = metros(alerta.maximo_m)
  if (alerta.limitado_por === 'BERCO') {
    return `${calado} Os berços que servem ao navio aceitam até ${maximo}.`
  }
  if (alerta.passa_em) {
    return `${calado} Com a maré da chegada, o canal permite até ${maximo}. Passa a partir de ${momento(alerta.passa_em)}.`
  }
  return `${calado} Mesmo na maré mais alta da previsão, o canal permite até ${maximo}.`
}

function descreverChegada(alerta: Alertas['chegadas'][number]): string {
  const { aplicada, arrastados } = alerta
  const [de, para] = [momento(alerta.de), momento(alerta.para)]
  const mudanca = aplicada
    ? `Passou de ${de} para ${para}.`
    : `O porto informa ${para}; aqui está ${de}.`
  if (arrastados === 0) return mudanca
  return `${mudanca} ${arrastados === 1 ? 'Atrasa outro navio.' : `Atrasa outros ${arrastados} navios.`}`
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
            {tudo ? 'Mostrar menos' : `Mostrar mais ${itens.length - RESUMO}`}
          </button>
        )}
        {link}
      </div>
    </section>
  )
}
