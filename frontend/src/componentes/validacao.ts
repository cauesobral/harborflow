import { z } from 'zod'

/** Para campos `type="number"` registrados com `valueAsNumber`: vazio chega como NaN. */
export const numero = z.number({ error: 'Informe um número.' })
export const positivo = numero.positive('Use um valor maior que zero.')
export const texto = z.string().trim().min(1, 'Preencha este campo.').max(100, 'Até 100 letras.')
export const textoOpcional = z.string().trim().max(100, 'Até 100 letras.')
