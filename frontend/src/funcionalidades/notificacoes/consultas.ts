import { useQuery } from '@tanstack/react-query'
import { useCallback, useState } from 'react'
import { type Alertas, api, ler } from '@/api/cliente'
import { chaveDoPorto } from '@/app/porto'

const CINCO_MINUTOS = 5 * 60_000
const SETE_DIAS = 7 * 24 * 60 * 60_000

/** Os alertas mudam também com o passar do tempo, mesmo que ninguém mexa no porto. */
export const useAlertas = (portoId: string) =>
  useQuery({
    queryKey: [...chaveDoPorto(portoId), 'alertas'],
    queryFn: () =>
      ler(
        api.GET('/api/v1/portos/{porto_id}/alertas', { params: { path: { porto_id: portoId } } }),
      ),
    refetchInterval: CINCO_MINUTOS,
  })

export const idsDosAlertas = ({ conflitos, calados, chegadas }: Alertas) =>
  [...conflitos, ...calados, ...chegadas].map(({ id }) => id)

type Vistos = Record<string, number>

/**
 * Alertas que a pessoa já viu, guardados no navegador. Os visitantes da demonstração usam a mesma
 * conta: se isto ficasse na API, um apagaria os avisos do outro.
 */
export function useAlertasVistos(usuarioId: string) {
  const chave = `alertas-vistos:${usuarioId}`
  const [vistos, setVistos] = useState(() => carregar(chave))
  const marcar = useCallback(
    (ids: string[]) => {
      const agora = Date.now()
      // Relê para não perder o que outra aba marcou
      const recentes = Object.entries(carregar(chave)).filter(([, em]) => agora - em < SETE_DIAS)
      const novos = Object.fromEntries([...recentes, ...ids.map((id) => [id, agora] as const)])
      setVistos(novos)
      try {
        localStorage.setItem(chave, JSON.stringify(novos))
      } catch {
        // Sem espaço ou bloqueado pelo navegador: valem só até recarregar a página
      }
    },
    [chave],
  )
  return { vistos, marcar }
}

function carregar(chave: string): Vistos {
  try {
    return JSON.parse(localStorage.getItem(chave) ?? '{}') as Vistos
  } catch {
    return {}
  }
}
