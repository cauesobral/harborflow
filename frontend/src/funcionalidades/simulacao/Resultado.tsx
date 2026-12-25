import { t } from 'i18next'
import { useState } from 'react'
import { Trans } from 'react-i18next'
import type { Cenario, Simulacao } from '@/api/cliente'
import { usePodeOperar, usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { MensagemDeErro } from '@/componentes/Campo'
import { diferenca, diferencaEmDolares, momento, momentoOuNada } from '@/componentes/formatos'
import { Tabela } from '@/componentes/Tabela'
import { LinhaDoTempo } from '@/funcionalidades/plano/LinhaDoTempo'
import { type Pedido, useMudarChegada } from './consultas'

type Props = { simulacao: Simulacao; pedido: Pedido; aoAplicar: () => void }

export function Resultado({ simulacao, pedido, aoAplicar }: Props) {
  const { mantido, ajustado, nova_chegada } = simulacao
  const [escolhido, setEscolhido] = useState<'mantido' | 'ajustado'>('ajustado')
  const cenario = (escolhido === 'ajustado' && ajustado) || mantido
  const comCusto = Boolean(pedido.demurrage)
  return (
    <section aria-labelledby="resultado" className="grid grid-cols-1 gap-6">
      <div role="status">
        <h2 id="resultado">{titulo(mantido)}</h2>
        {!ajustado && mantido.impactos.length > 0 && (
          <p className="mt-1.5 text-suave">{t('resultado.semMelhora')}</p>
        )}
      </div>
      {ajustado ? (
        <fieldset className="grid gap-4 md:grid-cols-2">
          <legend className="sr-only">{t('resultado.comoReagir')}</legend>
          <Opcao
            nome={t('resultado.ajustar')}
            nota={t('resultado.notaDoAjuste')}
            cenario={ajustado}
            comCusto={comCusto}
            marcada={escolhido === 'ajustado'}
            aoMarcar={() => setEscolhido('ajustado')}
          />
          <Opcao
            nome={t('resultado.manter')}
            nota={t('resultado.notaDeManter')}
            cenario={mantido}
            comCusto={comCusto}
            marcada={escolhido === 'mantido'}
            aoMarcar={() => setEscolhido('mantido')}
          />
        </fieldset>
      ) : (
        mantido.impactos.length > 0 && <Numeros cenario={mantido} comCusto={comCusto} />
      )}
      {cenario.impactos.length > 0 && <Mudancas cenario={cenario} comCusto={comCusto} />}
      <LinhaDoTempo plano={cenario.plano} destaque={pedido.navio} />
      {comCusto && <SobreOCusto />}
      {nova_chegada && (
        <Aplicar navio={pedido.navio} novaChegada={nova_chegada} aoAplicar={aoAplicar} />
      )}
    </section>
  )
}

function titulo({ impactos, outros_atrasados }: Cenario): string {
  if (impactos.length === 0) return t('resultado.semMudanca')
  if (outros_atrasados === 0) return t('resultado.semPrejuizo')
  return t('resultado.atrasam', { count: outros_atrasados })
}

function Opcao({
  nome,
  nota,
  cenario,
  comCusto,
  marcada,
  aoMarcar,
}: {
  nome: string
  nota: string
  cenario: Cenario
  comCusto: boolean
  marcada: boolean
  aoMarcar: () => void
}) {
  return (
    <label
      className={`grid content-start gap-3 rounded-lg p-4 ring-inset ${marcada ? 'bg-creme ring-2 ring-marrom' : 'ring-1 ring-suave'}`}
    >
      <span className="flex items-center gap-2.5 font-semibold text-lg">
        <input
          type="radio"
          name="cenario"
          className="size-5 accent-marrom"
          checked={marcada}
          onChange={aoMarcar}
        />
        {nome}
      </span>
      <span>{nota}</span>
      <Numeros cenario={cenario} comCusto={comCusto} />
    </label>
  )
}

function Numeros({ cenario, comCusto }: { cenario: Cenario; comCusto: boolean }) {
  const numeros = [
    [t('resultado.outrosAtrasados'), String(cenario.outros_atrasados)],
    [t('resultado.atrasoSomado'), diferenca(cenario.atraso_total_h)],
    ...(comCusto ? [[t('resultado.diferencaNaDemurrage'), custo(cenario.demurrage)]] : []),
  ]
  return (
    <span className="flex flex-wrap gap-x-8 gap-y-2">
      {numeros.map(([nome, valor]) => (
        <span key={nome} className="grid">
          <span className="text-sm text-suave">{nome}</span>
          <strong className="font-titulo text-xl">{valor}</strong>
        </span>
      ))}
    </span>
  )
}

function Mudancas({ cenario, comCusto }: { cenario: Cenario; comCusto: boolean }) {
  const trocas = cenario.impactos.filter((i) => i.berco_antes !== i.berco_depois)
  return (
    <div>
      {trocas.length > 0 && (
        <p className="mb-3">
          <strong>{t('resultado.outroBerco')}</strong>{' '}
          {trocas
            .map((i) =>
              t('resultado.troca', {
                navio: i.navio,
                antes: i.berco_antes,
                depois: i.berco_depois,
              }),
            )
            .join('; ')}
          .
        </p>
      )}
      <Tabela
        legenda={t('resultado.legenda')}
        itens={cenario.impactos}
        chave={(i) => i.escala_id}
        colunas={[
          { nome: t('geral.navio'), valor: (i) => i.navio },
          { nome: t('geral.berco'), valor: (i) => i.berco_depois },
          { nome: t('resultado.entradaAntes'), valor: (i) => momentoOuNada(i.entrada_antes) },
          { nome: t('resultado.entradaAgora'), valor: (i) => momentoOuNada(i.entrada_depois) },
          {
            nome: t('resultado.diferencaNaSaida'),
            valor: (i) => (i.atraso_h === 0 ? t('resultado.igual') : diferenca(i.atraso_h)),
          },
          ...(comCusto
            ? [
                {
                  nome: t('resultado.diferencaNaDemurrage'),
                  valor: (i: Cenario['impactos'][number]) => custo(i.demurrage),
                },
              ]
            : []),
        ]}
      />
    </div>
  )
}

const custo = (valor: number | null) =>
  valor === null ? t('resultado.naoSeAplica') : diferencaEmDolares(valor)

function SobreOCusto() {
  return <p className="max-w-prose text-sm text-suave">{t('resultado.sobreOCusto')}</p>
}

function Aplicar({
  navio,
  novaChegada,
  aoAplicar,
}: {
  navio: string
  novaChegada: string
  aoAplicar: () => void
}) {
  const { porto } = usePorto()
  const avisar = useAvisar()
  const mudar = useMudarChegada(porto.id)
  if (!usePodeOperar()) return null
  return (
    <div className="grid justify-items-start gap-3 border-linha border-t pt-5">
      <p>
        <Trans
          i18nKey="resultado.confirmou"
          values={{ momento: momento(novaChegada) }}
          components={{ forte: <strong /> }}
        />
      </p>
      <MensagemDeErro>{mudar.error?.message}</MensagemDeErro>
      <Botao
        ocupado={mudar.isPending}
        onClick={() =>
          mudar.mutate(
            { id: navio, chegada_prevista: novaChegada },
            {
              onSuccess: () => {
                aoAplicar()
                avisar(t('resultado.atualizada'))
              },
            },
          )
        }
      >
        {t('resultado.atualizar')}
      </Botao>
    </div>
  )
}
