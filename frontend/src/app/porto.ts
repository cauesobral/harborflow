import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useOutletContext } from 'react-router'
import { api, ler, type Porto, type Usuario } from '@/api/cliente'

export function usePortos() {
  return useQuery({
    queryKey: ['portos'],
    queryFn: () => ler(api.GET('/api/v1/portos')),
  })
}

/** Tudo o que depende do porto começa por esta chave, para ser recarregado de uma vez. */
export const chaveDoPorto = (portoId: string) => ['porto', portoId] as const

export type ContextoDoPorto = { porto: Porto; usuario: Usuario }

/** Porto da URL e usuário conectado, já validados pelo layout. */
export const usePorto = () => useOutletContext<ContextoDoPorto>()

/** Falso para o visitante, que só consulta. Quem barra as alterações é a API. */
export const usePodeOperar = () => usePorto().usuario.perfil !== 'VISITANTE'

/** Recarrega o porto também quando falha: um 409 indica que outra pessoa mudou a fila. */
export function useOperacao<Entrada, Saida>(
  portoId: string,
  mutationFn: (entrada: Entrada) => Promise<Saida>,
) {
  const consultas = useQueryClient()
  return useMutation({
    mutationFn,
    onSettled: () => consultas.invalidateQueries({ queryKey: chaveDoPorto(portoId) }),
  })
}
