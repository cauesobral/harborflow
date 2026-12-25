import type { Porto } from '@/api/cliente'
import { momento } from '@/componentes/formatos'
import { useImportacao } from './consultas'

/** De quando é a situação publicada pelo porto. Some nos portos que não têm uma lista. */
export function EstadoDaImportacao({ porto }: { porto: Porto }) {
  const { data, isPending, isError } = useImportacao(porto.id)
  if (isPending) return <Aviso>Buscando a situação do porto…</Aviso>
  if (!isError && !data?.disponivel) return null
  const { atualizada_em, falhou } = data ?? {}
  if (!atualizada_em) {
    return (
      <Aviso>
        Sem informação de quem está no porto agora: não foi possível ler as listas publicadas por
        ele.
      </Aviso>
    )
  }
  return (
    <Aviso>
      {falhou
        ? `As listas do porto estão fora do ar. Os navios são os publicados em ${momento(atualizada_em)}.`
        : `Navios esperados, fundeados e atracados publicados pelo ${porto.nome}, lidos em ${momento(atualizada_em)}.`}
    </Aviso>
  )
}

function Aviso({ children }: { children: string }) {
  return (
    <p role="status" className="mb-4 text-suave">
      {children}
    </p>
  )
}
