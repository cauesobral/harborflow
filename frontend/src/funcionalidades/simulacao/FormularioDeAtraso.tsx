import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { Botao } from '@/componentes/Botao'
import { Campo, Selecao } from '@/componentes/Campo'
import { numero, numeroOpcional, positivo, positivoOpcional } from '@/componentes/validacao'
import type { Pedido } from './consultas'

const EXEMPLO = { estadia: 72, demurrage: 20_000 }

const esquema = z
  .object({
    navio: z.string(),
    atraso: positivo.max(720, 'Até 720 horas.'),
    estadia: numero.min(0, 'Use zero ou mais.').max(8760, 'Até 8.760 horas.').nullish(),
    demurrage: positivoOpcional,
  })
  .superRefine(({ estadia, demurrage }, contexto) => {
    if ((estadia ?? null) === null && (demurrage ?? null) !== null) {
      contexto.addIssue({ code: 'custom', path: ['estadia'], message: 'Informe também a estadia.' })
    }
    if ((demurrage ?? null) === null && (estadia ?? null) !== null) {
      contexto.addIssue({ code: 'custom', path: ['demurrage'], message: 'Informe também o valor.' })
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
          rotulo="Navio que atrasa"
          dica="Se já está atracado, sai mais tarde. Se está na fila, entra mais tarde. Se ainda vai chegar, chega mais tarde."
          {...register('navio')}
        >
          {navios.map(({ id, nome, berco, atracado }) => (
            <option key={id} value={id}>
              {nome} ({atracado ? 'atracado' : 'previsto'} no {berco})
            </option>
          ))}
        </Selecao>
        <Campo
          rotulo="Atraso (h)"
          erro={atraso?.message}
          {...medida}
          {...register('atraso', { valueAsNumber: true })}
        />
      </div>
      <fieldset>
        <legend className="font-semibold">Custo da demurrage (opcional)</legend>
        <p className="mt-1 mb-3 max-w-prose text-sm text-suave">
          É o que se paga ao armador quando o navio passa do tempo combinado no contrato. O prazo e
          o valor mudam de um navio para outro; aqui, os mesmos valem para todos.
        </p>
        <div className="grid gap-4 sm:grid-cols-2">
          <Campo
            rotulo="Estadia combinada (h)"
            dica="Da chegada à saída. Some as horas de graça depois do aviso de prontidão, se houver."
            erro={estadia?.message}
            {...medida}
            {...register('estadia', { setValueAs: numeroOpcional })}
          />
          <Campo
            rotulo="Demurrage por dia (US$)"
            erro={demurrage?.message}
            {...medida}
            {...register('demurrage', { setValueAs: numeroOpcional })}
          />
        </div>
      </fieldset>
      <div className="flex flex-wrap gap-3">
        <Botao type="submit">Simular</Botao>
        <Botao
          variante="secundario"
          onClick={() => {
            setValue('estadia', EXEMPLO.estadia, { shouldValidate: true })
            setValue('demurrage', EXEMPLO.demurrage, { shouldValidate: true })
          }}
        >
          Preencher custo com um exemplo
        </Botao>
      </div>
    </form>
  )
}
