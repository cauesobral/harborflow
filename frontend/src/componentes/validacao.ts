import { type ParseKeys, t } from 'i18next'
import { z } from 'zod'

/** A mensagem de um campo recusado, no idioma de quem a vê, e não no de quando o site abriu. */
export const erro = (chave: ParseKeys) => ({ error: () => t(chave) })

export const informeSenha = z.string().min(1, erro('validacao.informeSenha'))
export const senhasDiferentes = {
  path: ['confirmacao'],
  ...erro('validacao.senhasDiferentes'),
}

/** Para campos `type="number"` registrados com `valueAsNumber`: vazio chega como NaN. */
export const numero = z.number(erro('validacao.numero'))
export const positivo = numero.positive(erro('validacao.positivo'))
export const positivoOpcional = positivo.nullish()
/** Para `setValueAs` de um campo numérico que pode ficar vazio. */
export const numeroOpcional = (valor: string | number | null) =>
  valor === '' || valor === null ? null : Number(valor)
export const texto = z
  .string()
  .trim()
  .min(1, erro('validacao.obrigatorio'))
  .max(100, erro('validacao.ate100'))
export const email = z.email(erro('validacao.email'))
export const nomeDeUsuario = z
  .string()
  .trim()
  .regex(/^[A-Za-z0-9._-]{3,40}$/, erro('validacao.nomeDeUsuario'))
export const novaSenha = z
  .string()
  .min(8, erro('validacao.senhaCurta'))
  .max(128, erro('validacao.senhaLonga'))
export const horario = z.string().min(1, erro('validacao.horario'))
export const textoOpcional = z.string().trim().max(100, erro('validacao.ate100'))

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
