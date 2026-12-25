import { zodResolver } from '@hookform/resolvers/zod'
import { t } from 'i18next'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import type { Escala } from '@/api/cliente'
import { usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Campo, MarcarOpcao, MensagemDeErro, Selecao } from '@/componentes/Campo'
import { Dialogo } from '@/componentes/Dialogo'
import {
  ANUENTES,
  doCampo,
  nomeDaCarga,
  nomeDoAnuente,
  nomeDoTipoDeAtracacao,
  paraCampo,
  TIPOS_DE_ATRACACAO,
  TIPOS_DE_CARGA,
} from '@/componentes/formatos'
import {
  erro,
  horario,
  numeroOpcional,
  positivo,
  positivoOpcional,
  soAlterados,
  texto,
  textoOpcional,
} from '@/componentes/validacao'
import { useSalvarNavio } from './consultas'

const esquema = z.object({
  navio: z.object({
    nome: texto,
    comprimento_m: positivo,
    capacidade: positivoOpcional,
    imo: z
      .string()
      .trim()
      .regex(/^(\d{7})?$/, erro('navio.imoInvalido')),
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
  tipo_de_atracacao: z.enum(TIPOS_DE_ATRACACAO),
  anuencias: z.array(z.enum(ANUENTES)),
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
  const unidade = watch('carga.tipo') === 'CONTEINERES' ? t('geral.unidades') : t('geral.toneladas')
  const jaChegou = watch('chegada') === 'JA_CHEGOU'
  const medida = { type: 'number', step: 'any', inputMode: 'decimal' } as const

  return (
    <Dialogo
      titulo={escala ? t('geral.editarItem', { nome: escala.navio.nome }) : t('navio.incluir')}
      aoFechar={aoFechar}
    >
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
                const aviso = jaChegou ? 'navio.entrouNaFila' : 'navio.esperado'
                avisar(t(escala ? 'geral.atualizado' : aviso, { nome: dados.navio.nome }))
              },
            },
          )
        })}
      >
        <div className="sm:col-span-2">
          <Campo rotulo={t('navio.nome')} erro={navio?.nome?.message} {...register('navio.nome')} />
        </div>
        <Campo
          rotulo={t('navio.imo')}
          dica={t('navio.dicaDoImo')}
          inputMode="numeric"
          erro={navio?.imo?.message}
          {...register('navio.imo')}
        />
        <Campo
          rotulo={t('navio.boca')}
          dica={t('navio.dicaDaBoca')}
          erro={navio?.boca_m?.message}
          {...medida}
          {...register('navio.boca_m', { setValueAs: numeroOpcional })}
        />
        <Campo
          rotulo={t('navio.comprimento')}
          erro={navio?.comprimento_m?.message}
          {...medida}
          {...register('navio.comprimento_m', { valueAsNumber: true })}
        />
        <Campo
          rotulo={t('navio.calado')}
          dica={t('navio.dicaDoCalado')}
          erro={calado_m?.message}
          {...medida}
          {...register('calado_m', { valueAsNumber: true })}
        />
        <Selecao rotulo={t('geral.carga')} {...register('carga.tipo')}>
          {TIPOS_DE_CARGA.map((tipo) => (
            <option key={tipo} value={tipo}>
              {nomeDaCarga(tipo)}
            </option>
          ))}
        </Selecao>
        <Campo
          rotulo={t('navio.volume', { unidade })}
          erro={carga?.volume?.message}
          {...medida}
          {...register('carga.volume', { valueAsNumber: true })}
        />
        <Campo
          rotulo={t('navio.capacidade', { unidade })}
          dica={t('navio.dicaDaCapacidade')}
          erro={navio?.capacidade?.message}
          {...medida}
          {...register('navio.capacidade', { setValueAs: numeroOpcional })}
        />
        <Campo
          rotulo={t('navio.arqueacao')}
          dica={t('navio.dicaDaArqueacao')}
          erro={navio?.arqueacao_bruta?.message}
          {...medida}
          {...register('navio.arqueacao_bruta', { setValueAs: numeroOpcional })}
        />
        <Campo
          rotulo={t('navio.origem')}
          erro={carga?.origem?.message}
          {...register('carga.origem')}
        />
        <Campo
          rotulo={t('navio.destino')}
          erro={carga?.destino?.message}
          {...register('carga.destino')}
        />
        {!escala && (
          <Selecao rotulo={t('navio.oNavio')} {...register('chegada')}>
            <option value="JA_CHEGOU">{t('navio.jaChegou')}</option>
            <option value="VAI_CHEGAR">{t('navio.vaiChegar')}</option>
          </Selecao>
        )}
        {!escala?.chegou_em && (
          <Campo
            rotulo={jaChegou ? t('navio.chegada') : t('navio.previsao')}
            type="datetime-local"
            erro={errors.quando?.message}
            {...register('quando')}
          />
        )}
        <Selecao
          rotulo={t('politicas.TIPO_DE_ATRACACAO.nome')}
          dica={t('navio.dicaDoTipo')}
          {...register('tipo_de_atracacao')}
        >
          {TIPOS_DE_ATRACACAO.map((tipo) => (
            <option key={tipo} value={tipo}>
              {nomeDoTipoDeAtracacao(tipo)}
            </option>
          ))}
        </Selecao>
        <fieldset className="sm:col-span-2">
          <legend className="font-medium">{t('navio.anuencias')}</legend>
          <p className="text-sm text-suave">{t('navio.dicaDasAnuencias')}</p>
          <div className="grid sm:grid-cols-2">
            {ANUENTES.map((orgao) => (
              <MarcarOpcao
                key={orgao}
                rotulo={nomeDoAnuente(orgao)}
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
              {t('geral.voltar')}
            </Botao>
            <Botao type="submit" ocupado={salvar.isPending}>
              {escala ? t('geral.salvar') : t('navio.incluir')}
            </Botao>
          </div>
        </div>
      </form>
    </Dialogo>
  )
}
