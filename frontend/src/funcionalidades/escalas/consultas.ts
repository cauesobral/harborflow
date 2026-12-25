import { useQuery } from '@tanstack/react-query'
import { api, type Escala, ler, type Politica } from '@/api/cliente'
import { chaveDoPorto, useOperacao } from '@/app/porto'

export type DadosDoNavio = Pick<
  Escala,
  'navio' | 'carga' | 'calado_m' | 'tipo_de_atracacao' | 'anuencias'
> & {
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

const POR_PEDIDO = 100

/** Todos os esperados: a lista do porto pode passar do limite de um pedido. */
export function useEsperadas(portoId: string) {
  return useQuery({
    queryKey: [...chaveDoPorto(portoId), 'esperadas'],
    queryFn: async () => {
      const todas: Escala[] = []
      for (let pagina = 1; todas.length === (pagina - 1) * POR_PEDIDO; pagina++) {
        const escalas = await ler(
          api.GET('/api/v1/portos/{porto_id}/escalas', {
            params: {
              path: { porto_id: portoId },
              query: { situacao: 'ESPERADA', limite: POR_PEDIDO, pagina },
            },
          }),
        )
        if (escalas.length === 0) break
        todas.push(...escalas)
      }
      return todas
    },
  })
}

export const useSalvarNavio = (portoId: string) =>
  useOperacao(
    portoId,
    ({ id, dados: { chegou_em, ...dados } }: { id?: string; dados: DadosDoNavio }) =>
      id
        ? ler(
            api.PATCH('/api/v1/portos/{porto_id}/escalas/{escala_id}', {
              params: { path: { porto_id: portoId, escala_id: id } },
              body: dados,
            }),
          )
        : ler(
            api.POST('/api/v1/portos/{porto_id}/escalas', {
              params: { path: { porto_id: portoId } },
              body: { ...dados, chegou_em },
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
