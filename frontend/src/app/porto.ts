import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useOutletContext } from 'react-router'
import { api, ler, type Perfil, type Porto, type Usuario } from '@/api/cliente'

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

const PERFIS_QUE_OPERAM: Perfil[] = ['OPERADOR', 'ADMINISTRADOR']

const podeOperar = ({ perfil }: Usuario) => PERFIS_QUE_OPERAM.includes(perfil)

/** Falso para quem só consulta. Quem barra as alterações é a API. */
export const usePodeOperar = () => podeOperar(usePorto().usuario)

/** O visitante também pede relatórios, com limite, porque eles não alteram o porto. */
export const podePedirRelatorio = (usuario: Usuario) =>
  podeOperar(usuario) || usuario.perfil === 'VISITANTE'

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
