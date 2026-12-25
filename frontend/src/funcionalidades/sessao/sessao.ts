import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, ErroDaApi, ler, type Usuario } from '@/api/cliente'
import type { components } from '@/api/tipos.gerados'

export const CHAVE_DA_SESSAO = ['sessao'] as const

/** Usuário conectado, ou null quando não há sessão. */
export function useSessao() {
  return useQuery({
    queryKey: CHAVE_DA_SESSAO,
    staleTime: Number.POSITIVE_INFINITY,
    // Um administrador pode ter mudado o perfil ou o porto. Sem sessão, não há o que conferir
    refetchOnWindowFocus: ({ state }) => (state.data ? 'always' : false),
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

/** O que a tela de login pode oferecer, conforme as chaves configuradas na API. */
export function useOpcoesDeAcesso() {
  return useQuery({
    queryKey: ['opcoes-de-acesso'],
    staleTime: Number.POSITIVE_INFINITY,
    queryFn: () => ler(api.GET('/api/v1/contas/opcoes')),
  })
}

function useAoAbrirSessao() {
  const consultas = useQueryClient()
  return async (usuario: Usuario) => {
    // Uma consulta em andamento responderia depois, com a sessão de antes
    await consultas.cancelQueries({ queryKey: CHAVE_DA_SESSAO })
    // Nada do usuário anterior pode sobrar no cache
    consultas.removeQueries({ predicate: (c) => c.queryKey[0] !== 'sessao' })
    consultas.setQueryData(CHAVE_DA_SESSAO, usuario)
  }
}

type Corpos = components['schemas']

/** Entra com usuário e senha ou, sem credenciais, como visitante da demonstração. */
export function useEntrar() {
  const onSuccess = useAoAbrirSessao()
  return useMutation({
    mutationFn: (credenciais?: Corpos['CredenciaisEntrada']) =>
      ler(
        credenciais
          ? api.POST('/api/v1/sessao', { body: credenciais })
          : api.POST('/api/v1/sessao/visitante'),
      ),
    onSuccess,
  })
}

/** Entra com a conta do Google. A senha só é pedida para ligá-la a uma conta que já existe. */
export function useEntrarComGoogle() {
  const onSuccess = useAoAbrirSessao()
  return useMutation({
    mutationFn: (body: Corpos['GoogleEntrada']) => ler(api.POST('/api/v1/sessao/google', { body })),
    onSuccess,
  })
}

/** Cria a conta e já entra nela. */
export function useCadastrar() {
  const onSuccess = useAoAbrirSessao()
  return useMutation({
    mutationFn: (body: Corpos['ContaEntrada']) => ler(api.POST('/api/v1/contas', { body })),
    onSuccess,
  })
}

export function usePedirRecuperacao() {
  return useMutation({
    mutationFn: (body: Corpos['RecuperacaoEntrada']) =>
      ler(api.POST('/api/v1/contas/recuperacao', { body })),
  })
}

/** Troca a senha com o código do e-mail e já entra na conta. */
export function useDefinirNovaSenha() {
  const onSuccess = useAoAbrirSessao()
  return useMutation({
    mutationFn: (body: Corpos['NovaSenhaEntrada']) =>
      ler(api.POST('/api/v1/contas/nova-senha', { body })),
    onSuccess,
  })
}

export function useSair() {
  const consultas = useQueryClient()
  return useMutation({
    mutationFn: () => ler(api.DELETE('/api/v1/sessao')),
    onSuccess: async () => {
      await consultas.cancelQueries({ queryKey: CHAVE_DA_SESSAO })
      consultas.setQueryData(CHAVE_DA_SESSAO, null)
    },
  })
}
