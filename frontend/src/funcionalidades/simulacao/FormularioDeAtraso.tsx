import { zodResolver } from '@hookform/resolvers/zod'
import { t } from 'i18next'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { Botao } from '@/componentes/Botao'
import { Campo, Selecao } from '@/componentes/Campo'
import { erro, numero, numeroOpcional, positivo, positivoOpcional } from '@/componentes/validacao'
import type { Pedido } from './consultas'

const EXEMPLO = { estadia: 72, demurrage: 20_000 }

const esquema = z
  .object({
    navio: z.string(),
    atraso: positivo.max(720, erro('simulacao.ate720')),
    estadia: numero
      .min(0, erro('simulacao.zeroOuMais'))
      .max(8760, erro('simulacao.ate8760'))
      .nullish(),
    demurrage: positivoOpcional,
  })
  .superRefine(({ estadia, demurrage }, contexto) => {
    if ((estadia ?? null) === null && (demurrage ?? null) !== null) {
      contexto.addIssue({
        code: 'custom',
        path: ['estadia'],
        message: t('simulacao.informeEstadia'),
      })
    }
    if ((demurrage ?? null) === null && (estadia ?? null) !== null) {
      contexto.addIssue({
        code: 'custom',
        path: ['demurrage'],
        message: t('simulacao.informeValor'),
      })
    }
  })

type Navio = { id: string; nome: string; berco: string; atracado: boolean }

export function FormularioDeAtraso({
  navios,
  pedido,
  aoSimular,
}: {
  navios: Navio[]
  pedido: Pedido | null
  aoSimular: (pedido: Pedido) => void
}) {
  const conhecido = navios.find(({ id }) => id === pedido?.navio)
  const { register, handleSubmit, setValue, formState } = useForm<z.infer<typeof esquema>>({
    resolver: zodResolver(esquema),
    defaultValues: { atraso: 6, ...pedido, navio: (conhecido ?? navios[0])?.id },
  })
  const { atraso, estadia, demurrage } = formState.errors
  // Se o navio escolhido saiu do plano, a lista passa a mostrar o primeiro
  const enviar = (dados: Pedido) => {
    const noPlano = navios.some(({ id }) => id === dados.navio)
    aoSimular({ ...dados, navio: noPlano ? dados.navio : (navios[0]?.id ?? dados.navio) })
  }
  const medida = { type: 'number', step: 'any', inputMode: 'decimal' } as const
  return (
    <form noValidate className="grid max-w-3xl gap-5" onSubmit={handleSubmit(enviar)}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Selecao
          rotulo={t('simulacao.navio')}
          dica={t('simulacao.dicaDoNavio')}
          {...register('navio')}
        >
          {navios.map(({ id, nome, berco, atracado }) => (
            <option key={id} value={id}>
              {t(atracado ? 'simulacao.atracadoNo' : 'simulacao.previstoNo', { nome, berco })}
            </option>
          ))}
        </Selecao>
        <Campo
          rotulo={t('simulacao.atraso')}
          erro={atraso?.message}
          {...medida}
          {...register('atraso', { valueAsNumber: true })}
        />
      </div>
      <fieldset>
        <legend className="font-semibold">{t('simulacao.custo')}</legend>
        <p className="mt-1 mb-3 max-w-prose text-sm text-suave">{t('simulacao.oQueE')}</p>
        <div className="grid gap-4 sm:grid-cols-2">
          <Campo
            rotulo={t('simulacao.estadia')}
            dica={t('simulacao.dicaDaEstadia')}
            erro={estadia?.message}
            {...medida}
            {...register('estadia', { setValueAs: numeroOpcional })}
          />
          <Campo
            rotulo={t('simulacao.porDia')}
            erro={demurrage?.message}
            {...medida}
            {...register('demurrage', { setValueAs: numeroOpcional })}
          />
        </div>
      </fieldset>
      <div className="flex flex-wrap gap-3">
        <Botao type="submit">{t('simulacao.simular')}</Botao>
        <Botao
          variante="secundario"
          onClick={() => {
            setValue('estadia', EXEMPLO.estadia, { shouldValidate: true })
            setValue('demurrage', EXEMPLO.demurrage, { shouldValidate: true })
          }}
        >
          {t('simulacao.exemplo')}
        </Botao>
      </div>
    </form>
  )
}
