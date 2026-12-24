import { useQuery } from '@tanstack/react-query'
import { api, ler, type Politica } from '@/api/cliente'
import { chaveDoPorto, useOperacao } from '@/app/porto'

const UM_MINUTO = 60_000

export function usePainel(portoId: string) {
  return useQuery({
    queryKey: [...chaveDoPorto(portoId), 'painel'],
    queryFn: () =>
      ler(api.GET('/api/v1/portos/{porto_id}/painel', { params: { path: { porto_id: portoId } } })),
    refetchInterval: UM_MINUTO,
  })
}

export type Atracacao = { escala_id: string; berco_id: string; politica?: Politica }

export const useAtracar = (portoId: string) =>
  useOperacao(portoId, (body: Atracacao) =>
    ler(
      api.POST('/api/v1/portos/{porto_id}/atracacoes', {
        params: { path: { porto_id: portoId } },
        body,
      }),
    ),
  )

export const useLiberar = (portoId: string) =>
  useOperacao(portoId, (escalaId: string) =>
    ler(
      api.POST('/api/v1/portos/{porto_id}/atracacoes/{escala_id}/liberacao', {
        params: { path: { porto_id: portoId, escala_id: escalaId } },
      }),
    ),
  )

export const useAvancarTurno = (portoId: string) =>
  useOperacao(portoId, () =>
    ler(api.POST('/api/v1/portos/{porto_id}/turnos', { params: { path: { porto_id: portoId } } })),
  )
