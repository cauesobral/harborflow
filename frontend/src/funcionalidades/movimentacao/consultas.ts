import { useQuery } from '@tanstack/react-query'
import { api, type Evento, ler, type MotivoDaParada, type Politica } from '@/api/cliente'
import { chaveDoPorto, useOperacao } from '@/app/porto'

/** Painel, Movimentação, Navios e Berços leem daqui, e por isso mostram sempre a mesma coisa. */
export function usePainel(portoId: string) {
  return useQuery({
    queryKey: [...chaveDoPorto(portoId), 'painel'],
    queryFn: () =>
      ler(api.GET('/api/v1/portos/{porto_id}/painel', { params: { path: { porto_id: portoId } } })),
  })
}

type Manobra = {
  berco_id: string
  ocorrido_em: string
  praticos: number | null
  rebocadores: number | null
}
export type Atracacao = Manobra & { escala_id: string; politica?: Politica; motivo?: string }

export const useAtracar = (portoId: string) =>
  useOperacao(portoId, (body: Atracacao) =>
    ler(
      api.POST('/api/v1/portos/{porto_id}/atracacoes', {
        params: { path: { porto_id: portoId } },
        body,
      }),
    ),
  )

export const useMudarDeBerco = (portoId: string) =>
  useOperacao(portoId, ({ id, ...body }: Manobra & { id: string; motivo: string }) =>
    ler(
      api.POST('/api/v1/portos/{porto_id}/escalas/{escala_id}/mudanca-de-berco', {
        params: { path: { porto_id: portoId, escala_id: id } },
        body,
      }),
    ),
  )

/** Eventos que não dependem de um berço. */
export type EventoRegistravel = Exclude<Evento, 'ATRACACAO' | 'MUDANCA_DE_BERCO'>
type Registro = {
  id: string
  evento: EventoRegistravel
  ocorrido_em: string
  motivo?: string
  motivo_da_parada?: MotivoDaParada
}

export const useRegistrar = (portoId: string) =>
  useOperacao(portoId, ({ id, ...body }: Registro) =>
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
