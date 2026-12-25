import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import type { Anuente, Escala, TipoDeAtracacao } from '@/api/cliente'
import { usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Campo, MarcarOpcao, MensagemDeErro, Selecao } from '@/componentes/Campo'
import { Dialogo } from '@/componentes/Dialogo'
import {
  ANUENTES,
  CARGAS,
  doCampo,
  paraCampo,
  TIPOS_DE_ATRACACAO,
  TIPOS_DE_CARGA,
} from '@/componentes/formatos'
import {
  horario,
  numeroOpcional,
  positivo,
  positivoOpcional,
  soAlterados,
  texto,
  textoOpcional,
} from '@/componentes/validacao'
import { useSalvarNavio } from './consultas'

const PRIORIDADES = Object.keys(TIPOS_DE_ATRACACAO) as [TipoDeAtracacao]
const ORGAOS = Object.keys(ANUENTES) as [Anuente]

const esquema = z.object({
  navio: z.object({
    nome: texto,
    comprimento_m: positivo,
    capacidade: positivoOpcional,
    imo: z
      .string()
      .trim()
      .regex(/^(\d{7})?$/, 'São sete dígitos.'),
    boca_m: positivoOpcional,
    arqueacao_bruta: positivoOpcional,
  }),
  carga: z.object({
    tipo: z.enum(TIPOS_DE_CARGA),
    volume: positivo,
    origem: textoOpcional,
    destino: textoOpcional,
  }),
  calado_m: positivo,
  tipo_de_atracacao: z.enum(PRIORIDADES),
  anuencias: z.array(z.enum(ORGAOS)),
  chegada: z.enum(['JA_CHEGOU', 'VAI_CHEGAR']),
  quando: horario,
})

export function FormularioDeNavio({ escala, aoFechar }: { escala?: Escala; aoFechar: () => void }) {
  const { porto } = usePorto()
  const avisar = useAvisar()
  const salvar = useSalvarNavio(porto.id)
  const { register, handleSubmit, watch, formState } = useForm<z.infer<typeof esquema>>({
    resolver: zodResolver(esquema),
    defaultValues: escala
      ? {
          // Nulo é como o campo vazio é lido: com `undefined`, ele pareceria alterado
          navio: {
            ...escala.navio,
            comprimento_m: escala.navio.comprimento_m ?? undefined,
            imo: escala.navio.imo ?? '',
            capacidade: escala.navio.capacidade ?? null,
            boca_m: escala.navio.boca_m ?? null,
            arqueacao_bruta: escala.navio.arqueacao_bruta ?? null,
          },
          carga: escala.carga,
          calado_m: escala.calado_m ?? undefined,
          tipo_de_atracacao: escala.tipo_de_atracacao,
          anuencias: escala.anuencias,
          chegada: escala.chegou_em ? 'JA_CHEGOU' : 'VAI_CHEGAR',
          quando: paraCampo(new Date(escala.chegou_em ?? escala.chegada_prevista ?? Date.now())),
        }
      : {
          navio: { imo: '' },
          carga: { tipo: 'CONTEINERES', origem: '', destino: '' },
          tipo_de_atracacao: 'SEQUENCIAL',
          anuencias: [],
          chegada: 'JA_CHEGOU',
          quando: paraCampo(new Date()),
        },
  })
  const { errors, dirtyFields } = formState
  const { navio, carga, calado_m } = errors
  const unidade = watch('carga.tipo') === 'CONTEINERES' ? 'unidades' : 'toneladas'
  const jaChegou = watch('chegada') === 'JA_CHEGOU'
  const medida = { type: 'number', step: 'any', inputMode: 'decimal' } as const

  return (
    <Dialogo titulo={escala ? `Editar ${escala.navio.nome}` : 'Incluir navio'} aoFechar={aoFechar}>
      <form
        noValidate
        className="grid gap-4 sm:grid-cols-2"
        onSubmit={handleSubmit(({ chegada, quando, ...campos }) => {
          const horario = chegada === 'JA_CHEGOU' ? 'chegou_em' : 'chegada_prevista'
          const dados = {
            ...campos,
            navio: { ...campos.navio, imo: campos.navio.imo || null },
            [horario]: doCampo(quando),
          }
          salvar.mutate(
            escala
              ? {
                  id: escala.id,
                  dados: soAlterados(dados, { ...dirtyFields, [horario]: dirtyFields.quando }),
                }
              : { dados },
            {
              onSuccess: () => {
                aoFechar()
                avisar(
                  escala
                    ? `${dados.navio.nome} atualizado.`
                    : `${dados.navio.nome} ${jaChegou ? 'entrou na fila' : 'está entre os esperados'}.`,
                )
              },
            },
          )
        })}
      >
        <div className="sm:col-span-2">
          <Campo rotulo="Nome do navio" erro={navio?.nome?.message} {...register('navio.nome')} />
        </div>
        <Campo
          rotulo="Número IMO"
          dica="Opcional. Identifica o casco, mesmo se o nome mudar."
          inputMode="numeric"
          erro={navio?.imo?.message}
          {...register('navio.imo')}
        />
        <Campo
          rotulo="Boca (m)"
          dica="Opcional. É a largura do navio."
          erro={navio?.boca_m?.message}
          {...medida}
          {...register('navio.boca_m', { setValueAs: numeroOpcional })}
        />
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
          dica="Pode ficar para depois, mas sem ela o navio não atraca."
          erro={navio?.capacidade?.message}
          {...medida}
          {...register('navio.capacidade', { setValueAs: numeroOpcional })}
        />
        <Campo
          rotulo="Arqueação bruta"
          dica="Opcional. Define quantos rebocadores a manobra pede."
          erro={navio?.arqueacao_bruta?.message}
          {...medida}
          {...register('navio.arqueacao_bruta', { setValueAs: numeroOpcional })}
        />
        <Campo rotulo="Origem" erro={carga?.origem?.message} {...register('carga.origem')} />
        <Campo rotulo="Destino" erro={carga?.destino?.message} {...register('carga.destino')} />
        {!escala && (
          <Selecao rotulo="O navio" {...register('chegada')}>
            <option value="JA_CHEGOU">já está no porto</option>
            <option value="VAI_CHEGAR">ainda vai chegar</option>
          </Selecao>
        )}
        {!escala?.chegou_em && (
          <Campo
            rotulo={jaChegou ? 'Chegada' : 'Previsão de chegada'}
            type="datetime-local"
            erro={errors.quando?.message}
            {...register('quando')}
          />
        )}
        <Selecao
          rotulo="Tipo de atracação"
          dica="Define a prioridade. A regra geral é a sequencial."
          {...register('tipo_de_atracacao')}
        >
          {PRIORIDADES.map((tipo) => (
            <option key={tipo} value={tipo}>
              {TIPOS_DE_ATRACACAO[tipo]}
            </option>
          ))}
        </Selecao>
        <fieldset className="sm:col-span-2">
          <legend className="font-medium">Anuências já dadas</legend>
          <p className="text-sm text-suave">O navio só atraca quando os seis órgãos liberam.</p>
          <div className="grid sm:grid-cols-2">
            {ORGAOS.map((orgao) => (
              <MarcarOpcao
                key={orgao}
                rotulo={ANUENTES[orgao]}
                value={orgao}
                {...register('anuencias')}
              />
            ))}
          </div>
        </fieldset>
        <div className="grid gap-4 sm:col-span-2">
          <MensagemDeErro>{salvar.error?.message}</MensagemDeErro>
          <div className="flex flex-wrap justify-end gap-3">
            <Botao variante="secundario" onClick={aoFechar}>
              Voltar
            </Botao>
            <Botao type="submit" ocupado={salvar.isPending}>
              {escala ? 'Salvar' : 'Incluir navio'}
            </Botao>
          </div>
        </div>
      </form>
    </Dialogo>
  )
}
