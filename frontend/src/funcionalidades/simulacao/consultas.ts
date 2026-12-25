import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router'
import { api, ler } from '@/api/cliente'
import { chaveDoPorto, useOperacao } from '@/app/porto'

export type Pedido = {
  navio: string
  atraso: number
  estadia?: number | null
  demurrage?: number | null
}

/** O pedido fica no endereço, para que a simulação possa ser recarregada ou compartilhada. */
export function usePedido() {
  const [endereco, setEndereco] = useSearchParams()
  const numero = (nome: string) => {
    const texto = endereco.get(nome)
    return texto && Number.isFinite(Number(texto)) ? Number(texto) : null
  }
  const navio = endereco.get('navio')
  const atraso = numero('atraso')
  const pedido: Pedido | null =
    navio && atraso !== null
      ? { navio, atraso, estadia: numero('estadia'), demurrage: numero('demurrage') }
      : null
  return {
    pedido,
    simular: (novo: Pedido) =>
      setEndereco(
        Object.entries(novo).flatMap(([nome, valor]) =>
          valor === null || valor === undefined ? [] : [[nome, String(valor)]],
        ) as [string, string][],
      ),
    limpar: () => setEndereco({}),
  }
}

export function useSimulacao(portoId: string, { navio, atraso, estadia, demurrage }: Pedido) {
  const query = {
    escala_id: navio,
    atraso_h: atraso,
    estadia_h: estadia ?? undefined,
    demurrage_por_dia: demurrage ?? undefined,
  }
  return useQuery({
    queryKey: [...chaveDoPorto(portoId), 'simulacao', query],
    queryFn: () =>
      ler(
        api.GET('/api/v1/portos/{porto_id}/plano/simulacao', {
          params: { path: { porto_id: portoId }, query },
        }),
      ),
  })
}

export const useMudarChegada = (portoId: string) =>
  useOperacao(portoId, ({ id, chegada_prevista }: { id: string; chegada_prevista: string }) =>
    ler(
      api.PATCH('/api/v1/portos/{porto_id}/escalas/{escala_id}', {
        params: { path: { porto_id: portoId, escala_id: id } },
        body: { chegada_prevista },
      }),
    ),
  )
