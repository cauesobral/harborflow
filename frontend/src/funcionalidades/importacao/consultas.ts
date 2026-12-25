import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, ler, type Painel } from '@/api/cliente'
import { recarregarPorto } from '@/app/porto'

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
      if (estado.importou) void recarregarPorto(consultas, portoId)
      return estado
    },
    staleTime: DEZ_MINUTOS,
    refetchInterval: DEZ_MINUTOS,
  })
}

/**
 * Sem nenhuma leitura das listas do porto, um painel vazio não quer dizer que o porto está vazio:
 * as telas não podem afirmar que não há navios nem que os berços estão livres.
 */
export function useSemInformacao({ porto, bercos, fila, esperadas }: Painel) {
  const { data, isPending, isError } = useImportacao(porto.id)
  const haNavios = fila.length + esperadas.length > 0 || bercos.some((berco) => berco.escala)
  const semLeitura = isPending || isError || (data.disponivel && !data.atualizada_em)
  return semLeitura && !haNavios
}
