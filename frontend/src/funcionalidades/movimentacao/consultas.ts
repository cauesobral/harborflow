import { useQuery } from '@tanstack/react-query'
import { api, type Evento, ler, type Politica } from '@/api/cliente'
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

export type Atracacao = {
  escala_id: string
  berco_id: string
  politica?: Politica
  ocorrido_em: string
  motivo?: string
}

export const useAtracar = (portoId: string) =>
  useOperacao(portoId, (body: Atracacao) =>
    ler(
      api.POST('/api/v1/portos/{porto_id}/atracacoes', {
        params: { path: { porto_id: portoId } },
        body,
      }),
    ),
  )

export type EventoRegistravel = Exclude<Evento, 'ATRACACAO'>

export const useRegistrar = (portoId: string) =>
  useOperacao(
    portoId,
    ({ id, ...body }: { id: string; evento: EventoRegistravel; ocorrido_em: string }) =>
      ler(
        api.POST('/api/v1/portos/{porto_id}/escalas/{escala_id}/eventos', {
          params: { path: { porto_id: portoId, escala_id: id } },
          body,
        }),
      ),
  )

export const useCorrigir = (portoId: string) =>
  useOperacao(
    portoId,
    ({
      id,
      evento,
      ...body
    }: {
      id: string
      evento: Evento
      ocorrido_em: string
      motivo: string
    }) =>
      ler(
        api.PATCH('/api/v1/portos/{porto_id}/escalas/{escala_id}/eventos/{evento}', {
          params: { path: { porto_id: portoId, escala_id: id, evento } },
          body,
        }),
      ),
  )
