import { useQuery } from '@tanstack/react-query'
import { api, type Escala, ler, type Politica } from '@/api/cliente'
import { chaveDoPorto, useOperacao } from '@/app/porto'

export type DadosDoNavio = Pick<Escala, 'carga' | 'tipo_de_atracacao' | 'anuencias'> & {
  // O formulário exige as medidas que o porto pode deixar de informar
  navio: Escala['navio'] & { comprimento_m: number }
  calado_m: number
  chegada_prevista?: string
  chegou_em?: string
}

export function useFila(portoId: string, politica: Politica) {
  return useQuery({
    queryKey: [...chaveDoPorto(portoId), 'fila', politica],
    queryFn: () =>
      ler(
        api.GET('/api/v1/portos/{porto_id}/fila', {
          params: { path: { porto_id: portoId }, query: { politica } },
        }),
      ),
  })
}

export const useSalvarNavio = (portoId: string) =>
  useOperacao(
    portoId,
    (
      pedido:
        | { id: string; dados: Partial<DadosDoNavio> }
        | { id?: undefined; dados: DadosDoNavio },
    ) =>
      pedido.id !== undefined
        ? ler(
            api.PATCH('/api/v1/portos/{porto_id}/escalas/{escala_id}', {
              params: { path: { porto_id: portoId, escala_id: pedido.id } },
              body: pedido.dados,
            }),
          )
        : ler(
            api.POST('/api/v1/portos/{porto_id}/escalas', {
              params: { path: { porto_id: portoId } },
              body: pedido.dados,
            }),
          ),
  )

export const useCancelarEscala = (portoId: string) =>
  useOperacao(portoId, (id: string) =>
    ler(
      api.PATCH('/api/v1/portos/{porto_id}/escalas/{escala_id}', {
        params: { path: { porto_id: portoId, escala_id: id } },
        body: { situacao: 'CANCELADA' },
      }),
    ),
  )
