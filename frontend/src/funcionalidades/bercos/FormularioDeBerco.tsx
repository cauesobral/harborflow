import { zodResolver } from '@hookform/resolvers/zod'
import { t } from 'i18next'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { api, type Berco, ler, type TipoCarga } from '@/api/cliente'
import { useOperacao, usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Campo, MarcarOpcao, MensagemDeErro } from '@/componentes/Campo'
import { Dialogo } from '@/componentes/Dialogo'
import { nomeDaCarga, TIPOS_DE_CARGA } from '@/componentes/formatos'
import { erro, numeroOpcional, positivoOpcional, soAlterados, texto } from '@/componentes/validacao'

const esquema = z.object({
  identificador: texto,
  comprimento_max_m: positivoOpcional,
  calado_max_m: positivoOpcional,
  tipos_carga: z.array(z.enum(TIPOS_DE_CARGA)).min(1, erro('berco.umaCarga')),
  pranchas_minimas: z.partialRecord(z.enum(TIPOS_DE_CARGA), positivoOpcional),
  em_manutencao: z.boolean(),
})
type Dados = z.infer<typeof esquema>

function soPreenchidas(pranchas: Dados['pranchas_minimas']): Partial<Record<TipoCarga, number>> {
  return Object.fromEntries(Object.entries(pranchas).filter(([, minima]) => minima != null))
}

export function FormularioDeBerco({ berco, aoFechar }: { berco?: Berco; aoFechar: () => void }) {
  const { porto } = usePorto()
  const avisar = useAvisar()
  const salvar = useOperacao(porto.id, ({ pranchas_minimas, ...dados }: Dados) => {
    const body = { ...dados, pranchas_minimas: soPreenchidas(pranchas_minimas) }
    return berco
      ? ler(
          api.PATCH('/api/v1/portos/{porto_id}/bercos/{berco_id}', {
            params: { path: { porto_id: porto.id, berco_id: berco.id } },
            body: soAlterados(body, dirtyFields),
          }),
        )
      : ler(
          api.POST('/api/v1/portos/{porto_id}/bercos', {
            params: { path: { porto_id: porto.id } },
            body,
          }),
        )
  })
  const { register, handleSubmit, watch, formState } = useForm<Dados>({
    resolver: zodResolver(esquema),
    defaultValues: {
      identificador: '',
      tipos_carga: [],
      em_manutencao: false,
      ...berco,
      // Nulo é como o campo vazio é lido: com `undefined`, ele pareceria alterado
      comprimento_max_m: berco?.comprimento_max_m ?? null,
      calado_max_m: berco?.calado_max_m ?? null,
      pranchas_minimas: Object.fromEntries(
        TIPOS_DE_CARGA.map((tipo) => [tipo, berco?.pranchas_minimas?.[tipo] ?? null]),
      ),
    },
  })
  const { errors, dirtyFields } = formState

  return (
    <Dialogo
      titulo={berco ? t('geral.editarItem', { nome: berco.identificador }) : t('bercos.cadastrar')}
      aoFechar={aoFechar}
    >
      <form
        noValidate
        className="grid gap-4"
        onSubmit={handleSubmit((dados) =>
          salvar.mutate(dados, {
            onSuccess: () => {
              aoFechar()
              avisar(
                t(berco ? 'geral.atualizado' : 'berco.cadastrado', { nome: dados.identificador }),
              )
            },
          }),
        )}
      >
        <Campo
          rotulo={t('berco.identificador')}
          dica={t('berco.dicaDoIdentificador')}
          erro={errors.identificador?.message}
          {...register('identificador')}
        />
        <Campo
          rotulo={t('berco.maiorNavio')}
          dica={t('berco.dicaDoNavio')}
          type="number"
          step="any"
          inputMode="decimal"
          erro={errors.comprimento_max_m?.message}
          {...register('comprimento_max_m', { setValueAs: numeroOpcional })}
        />
        <Campo
          rotulo={t('berco.maiorCalado')}
          dica={t('berco.dicaDoCalado')}
          type="number"
          step="any"
          inputMode="decimal"
          erro={errors.calado_max_m?.message}
          {...register('calado_max_m', { setValueAs: numeroOpcional })}
        />
        <fieldset>
          <legend className="font-medium">{t('berco.cargasAceitas')}</legend>
          {TIPOS_DE_CARGA.map((tipo) => (
            <MarcarOpcao
              key={tipo}
              rotulo={nomeDaCarga(tipo)}
              value={tipo}
              {...register('tipos_carga')}
            />
          ))}
          <MensagemDeErro>{errors.tipos_carga?.message}</MensagemDeErro>
        </fieldset>
        {TIPOS_DE_CARGA.filter((tipo) => watch('tipos_carga').includes(tipo)).map((tipo) => (
          <Campo
            key={tipo}
            rotulo={t('berco.produtividade', { carga: nomeDaCarga(tipo).toLowerCase() })}
            dica={t('berco.dicaDaProdutividade', {
              unidade: tipo === 'CONTEINERES' ? t('geral.unidades') : t('geral.toneladas'),
            })}
            type="number"
            step="any"
            inputMode="decimal"
            erro={errors.pranchas_minimas?.[tipo]?.message}
            {...register(`pranchas_minimas.${tipo}`, { setValueAs: numeroOpcional })}
          />
        ))}
        <MarcarOpcao rotulo={t('geral.emManutencao')} {...register('em_manutencao')} />
        <MensagemDeErro>{salvar.error?.message}</MensagemDeErro>
        <div className="flex flex-wrap justify-end gap-3">
          <Botao variante="secundario" onClick={aoFechar}>
            {t('geral.voltar')}
          </Botao>
          <Botao type="submit" ocupado={salvar.isPending}>
            {berco ? t('geral.salvar') : t('berco.acao')}
          </Botao>
        </div>
      </form>
    </Dialogo>
  )
}
