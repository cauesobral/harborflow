import type { Conta } from '@/api/cliente'

const TAMANHOS = { pequeno: 'size-9 text-lg', grande: 'size-28 text-5xl' }

type Props = { conta: Conta; tamanho?: keyof typeof TAMANHOS; previa?: string }

/** A foto da conta ou, sem ela, a inicial do nome. O nome aparece ao lado, então é decorativa. */
export function Avatar({ conta, tamanho = 'pequeno', previa }: Props) {
  // O endereço muda junto com a foto, para o navegador não mostrar a antiga
  const endereco =
    previa ?? (conta.foto_em && `/api/v1/conta/foto?v=${encodeURIComponent(conta.foto_em)}`)
  const estilo = `shrink-0 rounded-full ${TAMANHOS[tamanho]}`
  if (endereco) return <img src={endereco} alt="" className={`object-cover ${estilo}`} />
  return (
    <span
      aria-hidden="true"
      className={`grid place-items-center bg-marrom font-semibold font-titulo text-white uppercase ${estilo}`}
    >
      {conta.nome_usuario[0]}
    </span>
  )
}
