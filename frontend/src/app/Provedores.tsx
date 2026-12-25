import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { type ReactNode, useState } from 'react'
import { ErroDaApi } from '@/api/cliente'
import { ProvedorDeAvisos } from '@/componentes/Avisos'
import { CHAVE_DA_SESSAO } from '@/funcionalidades/sessao/sessao'
import { manterPortosEmDia } from './porto'

export function criarClienteDeConsultas(): QueryClient {
  // Um 401 em qualquer tela significa sessão expirada: sem usuário, as rotas levam ao login
  const aoFalhar = (erro: Error) => {
    if (erro instanceof ErroDaApi && erro.status === 401) {
      cliente.setQueryData(CHAVE_DA_SESSAO, null)
    }
  }
  const cliente = new QueryClient({
    queryCache: new QueryCache({ onError: aoFalhar }),
    mutationCache: new MutationCache({ onError: aoFalhar }),
    defaultOptions: {
      queries: {
        staleTime: 10_000,
        // Só vale repetir quando a falha é de rede ou do servidor
        retry: (falhas, erro) =>
          falhas < 2 && !(erro instanceof ErroDaApi && erro.status >= 400 && erro.status < 500),
      },
    },
  })
  manterPortosEmDia(cliente)
  return cliente
}

export function Provedores({ children }: { children: ReactNode }) {
  const [cliente] = useState(criarClienteDeConsultas)
  return (
    <QueryClientProvider client={cliente}>
      <ProvedorDeAvisos>{children}</ProvedorDeAvisos>
    </QueryClientProvider>
  )
}
