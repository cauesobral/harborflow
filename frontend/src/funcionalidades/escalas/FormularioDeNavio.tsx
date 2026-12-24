import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import type { Escala } from '@/api/cliente'
import { usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Campo, MensagemDeErro, Selecao } from '@/componentes/Campo'
import { Dialogo } from '@/componentes/Dialogo'
import { CARGAS, TIPOS_DE_CARGA } from '@/componentes/formatos'
import { positivo, texto, textoOpcional } from '@/componentes/validacao'
import { useSalvarNavio } from './consultas'

const esquema = z.object({
  navio: z.object({ nome: texto, comprimento_m: positivo, capacidade: positivo }),
  carga: z.object({
    tipo: z.enum(['CONTEINERES', 'GRANEL', 'PETROLEO']),
    volume: positivo,
    origem: textoOpcional,
    destino: textoOpcional,
  }),
  calado_m: positivo,
})

export function FormularioDeNavio({ escala, aoFechar }: { escala?: Escala; aoFechar: () => void }) {
  const { porto } = usePorto()
  const avisar = useAvisar()
  const salvar = useSalvarNavio(porto.id)
  const { register, handleSubmit, watch, formState } = useForm<z.infer<typeof esquema>>({
    resolver: zodResolver(esquema),
    defaultValues: escala
      ? { navio: escala.navio, carga: escala.carga, calado_m: escala.calado_m }
      : { carga: { tipo: 'CONTEINERES', origem: '', destino: '' } },
  })
  const { navio, carga, calado_m } = formState.errors
  const unidade = watch('carga.tipo') === 'CONTEINERES' ? 'unidades' : 'toneladas'
  const medida = { type: 'number', step: 'any', inputMode: 'decimal' } as const

  return (
    <Dialogo titulo={escala ? `Editar ${escala.navio.nome}` : 'Incluir navio'} aoFechar={aoFechar}>
      <form
        noValidate
        className="grid gap-4 sm:grid-cols-2"
        onSubmit={handleSubmit((dados) =>
          salvar.mutate(
            { id: escala?.id, dados },
            {
              onSuccess: () => {
                aoFechar()
                avisar(
                  escala
                    ? `${dados.navio.nome} atualizado.`
                    : `${dados.navio.nome} entrou na fila.`,
                )
              },
            },
          ),
        )}
      >
        <div className="sm:col-span-2">
          <Campo rotulo="Nome do navio" erro={navio?.nome?.message} {...register('navio.nome')} />
        </div>
        <Campo
          rotulo="Comprimento (m)"
          erro={navio?.comprimento_m?.message}
          {...medida}
          {...register('navio.comprimento_m', { valueAsNumber: true })}
        />
        <Campo
          rotulo="Calado (m)"
          dica="Com a carga desta viagem."
          erro={calado_m?.message}
          {...medida}
          {...register('calado_m', { valueAsNumber: true })}
        />
        <Selecao rotulo="Carga" {...register('carga.tipo')}>
          {TIPOS_DE_CARGA.map((tipo) => (
            <option key={tipo} value={tipo}>
              {CARGAS[tipo]}
            </option>
          ))}
        </Selecao>
        <Campo
          rotulo={`Volume (${unidade})`}
          erro={carga?.volume?.message}
          {...medida}
          {...register('carga.volume', { valueAsNumber: true })}
        />
        <Campo
          rotulo={`Capacidade (${unidade})`}
          erro={navio?.capacidade?.message}
          {...medida}
          {...register('navio.capacidade', { valueAsNumber: true })}
        />
        <Campo rotulo="Origem" erro={carga?.origem?.message} {...register('carga.origem')} />
        <Campo rotulo="Destino" erro={carga?.destino?.message} {...register('carga.destino')} />
        <div className="grid gap-4 sm:col-span-2">
          <MensagemDeErro>{salvar.error?.message}</MensagemDeErro>
          <div className="flex flex-wrap justify-end gap-3">
            <Botao variante="secundario" onClick={aoFechar}>
              Voltar
            </Botao>
            <Botao type="submit" ocupado={salvar.isPending}>
              {escala ? 'Salvar' : 'Incluir na fila'}
            </Botao>
          </div>
        </div>
      </form>
    </Dialogo>
  )
}
