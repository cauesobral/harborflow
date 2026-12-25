import type { Porto } from '@/api/cliente'
import { momento } from '@/componentes/formatos'
import { useImportacao } from './consultas'

/** De quando são os navios anunciados. Some nos portos que não têm uma lista. */
export function EstadoDaImportacao({ porto }: { porto: Porto }) {
  const { data, isPending } = useImportacao(porto.id)
  if (isPending) return <Aviso>Buscando os navios anunciados pelo porto…</Aviso>
  if (!data?.disponivel) return null
  const { atualizada_em, falhou } = data
  if (!atualizada_em) {
    return falhou && <Aviso>Não foi possível ler a lista de navios do porto agora.</Aviso>
  }
  return (
    <Aviso>
      {falhou
        ? `A lista do porto está fora do ar. Os navios anunciados são de ${momento(atualizada_em)}.`
        : `Navios anunciados pelo ${porto.nome}, atualizados em ${momento(atualizada_em)}.`}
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
