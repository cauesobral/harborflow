import { type QueryClient, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useOutletContext } from 'react-router'
import { api, type Conta, ler, type Perfil, type Porto, type Usuario } from '@/api/cliente'
import type { components } from '@/api/tipos.gerados'

const CHAVE_DOS_PORTOS = ['portos'] as const
const UM_MINUTO = 60_000

/**
 * O que toda tela de um porto segue: consulta de novo ao abrir, ao voltar à aba e a cada minuto,
 * para mostrar também o que outra pessoa mudou. Com a aba escondida, não consulta.
 */
export function manterPortosEmDia(consultas: QueryClient) {
  for (const chave of [CHAVE_DOS_PORTOS, ['porto']]) {
    consultas.setQueryDefaults(chave, { staleTime: 0, refetchInterval: UM_MINUTO })
  }
}

export function usePortos() {
  return useQuery({
    queryKey: CHAVE_DOS_PORTOS,
    queryFn: () => ler(api.GET('/api/v1/portos')),
  })
}

/** Tudo o que depende do porto começa por esta chave, para ser recarregado de uma vez. */
export const chaveDoPorto = (portoId: string) => ['porto', portoId] as const

export type ContextoDoPorto = { porto: Porto; usuario: Conta }

/** Porto da URL e usuário conectado, já validados pelo layout. */
export const usePorto = () => useOutletContext<ContextoDoPorto>()

const PERFIS_QUE_OPERAM: Perfil[] = ['OPERADOR', 'ADMINISTRADOR']

const podeOperar = ({ perfil }: Usuario) => PERFIS_QUE_OPERAM.includes(perfil)

/** Falso para quem só consulta. Quem barra as alterações é a API. */
export const usePodeOperar = () => podeOperar(usePorto().usuario)

/** O visitante também pede relatórios, com limite, porque eles não alteram o porto. */
export const podePedirRelatorio = (usuario: Usuario) =>
  podeOperar(usuario) || usuario.perfil === 'VISITANTE'

/**
 * Recarrega a tela aberta e descarta as outras, que não podem reaparecer com os dados de antes.
 */
export function recarregarPorto(consultas: QueryClient, portoId: string) {
  consultas.removeQueries({ queryKey: chaveDoPorto(portoId), type: 'inactive' })
  return consultas.invalidateQueries({ queryKey: chaveDoPorto(portoId) })
}

/** Recarrega o porto também quando falha: um 409 indica que outra pessoa mudou a fila. */
export function useOperacao<Entrada, Saida>(
  portoId: string,
  mutationFn: (entrada: Entrada) => Promise<Saida>,
) {
  const consultas = useQueryClient()
  return useMutation({
    mutationFn,
    onSettled: () => recarregarPorto(consultas, portoId),
  })
}

type Configuracao = components['schemas']['ConfiguracaoEntrada']

/** Os limites e a política aparecem no porto e em tudo o que é calculado a partir dele. */
export function useConfigurarPorto(portoId: string) {
  const consultas = useQueryClient()
  return useMutation({
    mutationFn: (body: Configuracao) =>
      ler(
        api.PATCH('/api/v1/portos/{porto_id}/configuracao', {
          params: { path: { porto_id: portoId } },
          body,
        }),
      ),
    onSettled: () =>
      Promise.all([
        consultas.invalidateQueries({ queryKey: CHAVE_DOS_PORTOS }),
        recarregarPorto(consultas, portoId),
      ]),
  })
}
