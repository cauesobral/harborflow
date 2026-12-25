import type { ComponentProps } from 'react'

const VARIANTES = {
  principal: 'bg-marrom text-white hover:bg-tinta',
  secundario: 'bg-white text-tinta ring-[1.5px] ring-inset ring-suave hover:bg-creme',
  perigo: 'bg-erro text-white hover:brightness-90',
}

const TAMANHOS = { normal: 'min-h-11 px-5', pequeno: 'min-h-9 px-3 text-sm' }

/** Também veste os links que têm papel de botão. */
export const estiloDeBotao = (
  variante: keyof typeof VARIANTES = 'principal',
  tamanho: keyof typeof TAMANHOS = 'normal',
) =>
  `inline-flex items-center justify-center rounded-md py-1.5 font-semibold disabled:opacity-50 ${VARIANTES[variante]} ${TAMANHOS[tamanho]}`

type Props = ComponentProps<'button'> & {
  variante?: keyof typeof VARIANTES
  tamanho?: keyof typeof TAMANHOS
  ocupado?: boolean
}

export function Botao({
  variante = 'principal',
  tamanho = 'normal',
  ocupado = false,
  type = 'button',
  className = '',
  disabled,
  ...resto
}: Props) {
  return (
    <button
      type={type}
      disabled={disabled || ocupado}
      aria-busy={ocupado}
      className={`${estiloDeBotao(variante, tamanho)} ${className}`}
      {...resto}
    />
  )
}
