import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, ler, type Politica } from '@/api/cliente'
import { chaveDoPorto } from '@/app/porto'

const UM_MINUTO = 60_000

export function usePainel(portoId: string) {
  return useQuery({
    queryKey: [...chaveDoPorto(portoId), 'painel'],
    queryFn: () =>
      ler(api.GET('/api/v1/portos/{porto_id}/painel', { params: { path: { porto_id: portoId } } })),
    refetchInterval: UM_MINUTO,
  })
}

/** Recarrega o porto também quando falha: um 409 indica que outra pessoa mudou a fila. */
function useOperacao<Entrada, Saida>(
  portoId: string,
  mutationFn: (entrada: Entrada) => Promise<Saida>,
) {
  const consultas = useQueryClient()
  return useMutation({
    mutationFn,
    onSettled: () => consultas.invalidateQueries({ queryKey: chaveDoPorto(portoId) }),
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
