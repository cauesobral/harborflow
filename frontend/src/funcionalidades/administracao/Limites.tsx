import { zodResolver } from '@hookform/resolvers/zod'
import { useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { api, ler } from '@/api/cliente'
import { useOperacao, usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Campo, MensagemDeErro } from '@/componentes/Campo'
import { decimal } from '@/componentes/formatos'
import { numero, positivo } from '@/componentes/validacao'

const esquema = z.object({
  vento_critico_ms: positivo,
  chuva_critica_mm: positivo,
  mare_minima_m: numero,
})
type Dados = z.infer<typeof esquema>

const KMH_POR_MS = 3.6

export function Limites() {
  const { porto } = usePorto()
  const avisar = useAvisar()
  const consultas = useQueryClient()
  const salvar = useOperacao(porto.id, (limites: Dados) =>
    ler(
      api.PATCH('/api/v1/portos/{porto_id}/configuracao', {
        params: { path: { porto_id: porto.id } },
        body: { limites },
      }),
    ),
  )
  const { register, handleSubmit, watch, formState } = useForm<Dados>({
    resolver: zodResolver(esquema),
    defaultValues: porto.limites,
  })
  const vento = watch('vento_critico_ms')
  const campo = (nome: keyof Dados) => ({
    type: 'number',
    step: 'any',
    erro: formState.errors[nome]?.message,
    ...register(nome, { valueAsNumber: true }),
  })

  return (
    <form
      noValidate
      className="grid max-w-md gap-5"
      onSubmit={handleSubmit((dados) =>
        salvar.mutate(dados, {
          onSuccess: () => {
            void consultas.invalidateQueries({ queryKey: ['portos'] })
            avisar(`Limites do ${porto.nome} salvos.`)
          },
        }),
      )}
    >
      <p className="text-suave">
        Valem só para o {porto.nome}. O vento acima do limite impede a atracação, a chuva para a
        operação de granel sólido e a maré abaixo do mínimo gera um alerta.
      </p>
      <Campo
        rotulo="Vento crítico (m/s)"
        dica={vento > 0 ? `Equivale a ${decimal(vento * KMH_POR_MS)} km/h.` : undefined}
        {...campo('vento_critico_ms')}
      />
      <Campo rotulo="Chuva que para a operação (mm por hora)" {...campo('chuva_critica_mm')} />
      <Campo
        rotulo="Maré mínima (m)"
        dica="Acima do nível de redução, a referência das cartas náuticas."
        {...campo('mare_minima_m')}
      />
      <MensagemDeErro>{salvar.error?.message}</MensagemDeErro>
      <Botao type="submit" className="justify-self-start" ocupado={salvar.isPending}>
        Salvar limites
      </Botao>
    </form>
  )
}
