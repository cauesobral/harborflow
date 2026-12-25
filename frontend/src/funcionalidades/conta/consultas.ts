import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api, type Conta, ler } from '@/api/cliente'
import type { components } from '@/api/tipos.gerados'
import { CHAVE_DOS_USUARIOS } from '@/funcionalidades/administracao/FormularioDeUsuario'
import { CHAVE_DA_SESSAO } from '@/funcionalidades/sessao/sessao'

type Corpos = components['schemas']

/** Toda mudança devolve a conta atualizada, que passa a valer no site inteiro. */
function useMudarConta<Entrada>(mutationFn: (entrada: Entrada) => Promise<Conta>) {
  const consultas = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: async (conta) => {
      // Voltar da escolha do arquivo consulta a sessão, e a resposta antiga chegaria depois
      await consultas.cancelQueries({ queryKey: CHAVE_DA_SESSAO })
      consultas.setQueryData(CHAVE_DA_SESSAO, conta)
      void consultas.invalidateQueries({ queryKey: CHAVE_DOS_USUARIOS })
    },
  })
}

export const useAlterarNome = () =>
  useMudarConta((body: Corpos['ContaAlteracao']) => ler(api.PATCH('/api/v1/conta', { body })))

/** Pede o link que troca o e-mail. A conta ainda não muda. */
export const usePedirTrocaDeEmail = () =>
  useMutation({
    mutationFn: (body: Corpos['TrocaDeEmailEntrada']) =>
      ler(api.POST('/api/v1/conta/email', { body })),
  })

export const useConfirmarTrocaDeEmail = () =>
  useMudarConta((token: string) =>
    ler(api.POST('/api/v1/conta/email/confirmacao', { body: { token } })),
  )

export const useTrocarSenha = () =>
  useMudarConta((body: Corpos['TrocaDeSenhaEntrada']) =>
    ler(api.PUT('/api/v1/conta/senha', { body })),
  )

/** Grava a foto, em JPEG e base64, ou a remove, com null. */
export const useMudarFoto = () =>
  useMudarConta((imagem: string | null) =>
    ler(
      imagem === null
        ? api.DELETE('/api/v1/conta/foto')
        : api.PUT('/api/v1/conta/foto', { body: { imagem } }),
    ),
  )

export function useExcluirConta() {
  const consultas = useQueryClient()
  return useMutation({
    mutationFn: (confirmacao: string) =>
      ler(api.POST('/api/v1/conta/exclusao', { body: { confirmacao } })),
    onSuccess: async () => {
      await consultas.cancelQueries({ queryKey: CHAVE_DA_SESSAO })
      consultas.setQueryData(CHAVE_DA_SESSAO, null)
    },
  })
}
