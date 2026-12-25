import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type Conta, ErroDaApi, ler } from '@/api/cliente'
import type { components } from '@/api/tipos.gerados'

export const CHAVE_DA_SESSAO = ['sessao'] as const

/** Usuário conectado, ou null quando não há sessão. */
export function useSessao() {
  return useQuery({
    queryKey: CHAVE_DA_SESSAO,
    staleTime: Number.POSITIVE_INFINITY,
    // Um administrador pode ter mudado o perfil ou o porto. Sem sessão, não há o que conferir
    refetchOnWindowFocus: ({ state }) => (state.data ? 'always' : false),
    queryFn: async (): Promise<Conta | null> => {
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
  return async (usuario: Conta) => {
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

/** Pede o link que cria a conta. */
export function usePedirCadastro() {
  return useMutation({
    mutationFn: (body: Corpos['CadastroEntrada']) => ler(api.POST('/api/v1/contas', { body })),
  })
}

/** Cria a conta com o código do e-mail e já entra nela. */
export function useConfirmarCadastro() {
  const onSuccess = useAoAbrirSessao()
  return useMutation({
    mutationFn: (body: Corpos['ConfirmacaoEntrada']) =>
      ler(api.POST('/api/v1/contas/confirmacao', { body })),
    onSuccess,
  })
}

export function usePedirRecuperacao() {
  return useMutation({
    mutationFn: (body: Corpos['RecuperacaoEntrada']) =>
      ler(api.POST('/api/v1/contas/recuperacao', { body })),
  })
}

/** Confere o link antes de pedir a senha. Só um 422 diz que ele não vale mais. */
export function useLinkDaSenha(token: string, conferir: boolean) {
  return useQuery({
    queryKey: ['link-da-senha', token],
    enabled: conferir,
    staleTime: Number.POSITIVE_INFINITY,
    queryFn: async () => {
      await ler(api.POST('/api/v1/contas/nova-senha/conferencia', { body: { token } }))
      return true
    },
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
