import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, ErroDaApi, ler, type Usuario } from '@/api/cliente'

export const CHAVE_DA_SESSAO = ['sessao'] as const

/** Usuário conectado, ou null quando não há sessão. */
export function useSessao() {
  return useQuery({
    queryKey: CHAVE_DA_SESSAO,
    staleTime: Number.POSITIVE_INFINITY,
    queryFn: async (): Promise<Usuario | null> => {
      try {
        return await ler(api.GET('/api/v1/sessao'))
      } catch (erro) {
        if (erro instanceof ErroDaApi && erro.status === 401) return null
        throw erro
      }
    },
  })
}

export function useEntrar() {
  const consultas = useQueryClient()
  return useMutation({
    mutationFn: (credenciais: { nome_usuario: string; senha: string }) =>
      ler(api.POST('/api/v1/sessao', { body: credenciais })),
    onSuccess: (usuario) => {
      // Nada do usuário anterior pode sobrar no cache
      consultas.removeQueries({ predicate: (c) => c.queryKey[0] !== 'sessao' })
      consultas.setQueryData(CHAVE_DA_SESSAO, usuario)
    },
  })
}

export function useSair() {
  const consultas = useQueryClient()
  return useMutation({
    mutationFn: () => ler(api.DELETE('/api/v1/sessao')),
    onSuccess: () => consultas.setQueryData(CHAVE_DA_SESSAO, null),
  })
}
