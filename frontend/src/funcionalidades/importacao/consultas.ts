import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, ler } from '@/api/cliente'
import { chaveDoPorto } from '@/app/porto'

const DEZ_MINUTOS = 10 * 60_000

/**
 * Pede à API os navios anunciados pelo porto. Ela só consulta o porto uma vez por hora; nas outras
 * vezes, responde de quando são os dados.
 */
export function useImportacao(portoId: string) {
  const consultas = useQueryClient()
  return useQuery({
    queryKey: ['importacao', portoId],
    queryFn: async () => {
      const estado = await ler(
        api.POST('/api/v1/portos/{porto_id}/importacao', {
          params: { path: { porto_id: portoId } },
        }),
      )
      if (estado.importou) void consultas.invalidateQueries({ queryKey: chaveDoPorto(portoId) })
      return estado
    },
    staleTime: DEZ_MINUTOS,
    refetchInterval: DEZ_MINUTOS,
  })
}
