import { useQuery } from '@tanstack/react-query'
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
