import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { api, ler } from '@/api/cliente'
import { chaveDoPorto } from '@/app/porto'
import { POR_PAGINA } from '@/componentes/Paginacao'
import { type Filtros, invertido, paraConsulta } from './filtros'

/** Mantém a página anterior na tela enquanto a próxima carrega. */
export function useHistorico(portoId: string, filtros: Filtros, pagina: number) {
  const query = { ...paraConsulta(filtros), pagina, limite: POR_PAGINA }
  return useQuery({
    queryKey: [...chaveDoPorto(portoId), 'historico', query],
    queryFn: () =>
      ler(
        api.GET('/api/v1/portos/{porto_id}/historico', {
          params: { path: { porto_id: portoId }, query },
        }),
      ),
    enabled: !invertido(filtros),
    placeholderData: keepPreviousData,
  })
}

/** Navios e berços dos filtros, e as datas que o histórico cobre. */
export const useOpcoesDoHistorico = (portoId: string) =>
  useQuery({
    queryKey: [...chaveDoPorto(portoId), 'opcoes-do-historico'],
    queryFn: () =>
      ler(
        api.GET('/api/v1/portos/{porto_id}/historico/opcoes', {
          params: { path: { porto_id: portoId } },
        }),
      ),
  })
