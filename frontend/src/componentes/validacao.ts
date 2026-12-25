import { z } from 'zod'

/** Para campos `type="number"` registrados com `valueAsNumber`: vazio chega como NaN. */
export const numero = z.number({ error: 'Informe um número.' })
export const positivo = numero.positive('Use um valor maior que zero.')
export const positivoOpcional = positivo.nullish()
/** Para `setValueAs` de um campo numérico que pode ficar vazio. */
export const numeroOpcional = (valor: string | number | null) =>
  valor === '' || valor === null ? null : Number(valor)
export const texto = z.string().trim().min(1, 'Preencha este campo.').max(100, 'Até 100 letras.')
export const email = z.email('Informe um e-mail válido.')
export const nomeDeUsuario = z
  .string()
  .trim()
  .regex(
    /^[A-Za-z0-9._-]{3,40}$/,
    'De 3 a 40 letras sem acento, números, ponto, hífen ou sublinhado.',
  )
export const novaSenha = z
  .string()
  .min(8, 'Use ao menos 8 caracteres.')
  .max(128, 'Até 128 caracteres.')
export const horario = z.string().min(1, 'Informe a data e a hora.')
export const textoOpcional = z.string().trim().max(100, 'Até 100 letras.')

type Marcas = { readonly [campo: string]: unknown }

const alterado = (marca: unknown): boolean =>
  typeof marca === 'object' && marca !== null ? Object.values(marca).some(alterado) : marca === true

/**
 * Só os campos em que a pessoa mexeu, pelos `dirtyFields` do formulário. Enviar os outros
 * desfaria o que mudou no servidor com o formulário aberto.
 */
export const soAlterados = <T extends object>(dados: T, marcas: Marcas): Partial<T> =>
  Object.fromEntries(
    Object.entries(dados).filter(([campo]) => alterado(marcas[campo])),
  ) as Partial<T>
