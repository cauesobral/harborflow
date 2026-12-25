import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect } from 'react'
import { api, ler, type Relatorio, type Usuario } from '@/api/cliente'
import { podePedirRelatorio } from '@/app/porto'

const CHAVE = ['relatorios']
const INTERVALO_MS = 3000
/** Depois disso, o pedido se perdeu: não adianta continuar perguntando. */
const ESPERA_MAXIMA_MS = 60 * 60 * 1000

export const estaPendente = ({ situacao }: Relatorio) =>
  situacao === 'NA_FILA' || situacao === 'PROCESSANDO'

const aguardados = (relatorios: Relatorio[]) =>
  relatorios.filter(
    (r) => estaPendente(r) && Date.now() - Date.parse(r.pedido_em) < ESPERA_MAXIMA_MS,
  )

/** Os relatórios de quem está conectado. Só consulta de novo enquanto houver algum pendente. */
export const useRelatorios = (usuario: Usuario) =>
  useQuery({
    enabled: podePedirRelatorio(usuario),
    queryKey: CHAVE,
    queryFn: () => ler(api.GET('/api/v1/relatorios')),
    refetchInterval: ({ state }) =>
      aguardados(state.data?.relatorios ?? []).length > 0 && INTERVALO_MS,
  })

/**
 * Em produção não há um consumidor sempre ligado: cada pedido novo acorda a API para consumir a
 * fila. Vale também ao abrir o site, para um pedido que tenha ficado pelo caminho.
 */
export function useAcordarConsumidor(relatorios: Relatorio[]) {
  const consultas = useQueryClient()
  const { mutate: processar } = useMutation({
    mutationFn: () => ler(api.POST('/api/v1/relatorios/processar')),
    retry: 2,
    onSettled: () => consultas.invalidateQueries({ queryKey: CHAVE }),
  })
  const pendentes = aguardados(relatorios)
    .map(({ id }) => id)
    .join()
  useEffect(() => {
    if (pendentes) processar()
  }, [pendentes, processar])
}

export function usePedirRelatorio(portoId: string) {
  const consultas = useQueryClient()
  return useMutation({
    mutationFn: (periodo: { de: string; ate: string }) =>
      ler(
        api.POST('/api/v1/portos/{porto_id}/relatorios', {
          params: { path: { porto_id: portoId } },
          body: periodo,
        }),
      ),
    onSuccess: () => consultas.invalidateQueries({ queryKey: CHAVE }),
  })
}

export function useMarcarVistos() {
  const consultas = useQueryClient()
  return useMutation({
    mutationFn: (ids: string[]) => ler(api.POST('/api/v1/relatorios/vistos', { body: { ids } })),
    onSuccess: () => consultas.invalidateQueries({ queryKey: CHAVE }),
  })
}
