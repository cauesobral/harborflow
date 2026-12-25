import { useQuery } from '@tanstack/react-query'
import { api, ler } from '@/api/cliente'
import { chaveDoPorto } from '@/app/porto'

export function usePlano(portoId: string) {
  return useQuery({
    queryKey: [...chaveDoPorto(portoId), 'plano'],
    queryFn: () =>
      ler(api.GET('/api/v1/portos/{porto_id}/plano', { params: { path: { porto_id: portoId } } })),
  })
}
