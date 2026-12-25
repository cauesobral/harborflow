import { useState } from 'react'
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
          <p className="mt-1.5 text-suave">Trocar a ordem ou os berços não melhora este caso.</p>
        )}
      </div>
      {ajustado ? (
        <fieldset className="grid gap-4 md:grid-cols-2">
          <legend className="sr-only">Como reagir ao atraso</legend>
          <Opcao
            nome="Ajustar o plano"
            nota="Recomendado. Só muda navios que o atraso prejudica, sem atrasar os outros."
            cenario={ajustado}
            comCusto={comCusto}
            marcada={escolhido === 'ajustado'}
            aoMarcar={() => setEscolhido('ajustado')}
          />
          <Opcao
            nome="Manter o plano"
            nota="Cada navio espera no berço e na ordem em que já estava."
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
  if (impactos.length === 0) return 'O plano não muda: a espera por berço absorve o atraso'
  if (outros_atrasados === 0) return 'O atraso não prejudica nenhum outro navio'
  return outros_atrasados === 1
    ? 'Sem mudar o plano, mais 1 navio atrasa'
    : `Sem mudar o plano, mais ${outros_atrasados} navios atrasam`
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
    ['Outros navios atrasados', String(cenario.outros_atrasados)],
    ['Atraso somado', diferenca(cenario.atraso_total_h)],
    ...(comCusto ? [['Diferença na demurrage', custo(cenario.demurrage)]] : []),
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
          <strong>Outro berço:</strong>{' '}
          {trocas.map((i) => `${i.navio}, do ${i.berco_antes} para o ${i.berco_depois}`).join('; ')}
          .
        </p>
      )}
      <Tabela
        legenda="Navios que mudam de horário ou de berço"
        itens={cenario.impactos}
        chave={(i) => i.escala_id}
        colunas={[
          { nome: 'Navio', valor: (i) => i.navio },
          { nome: 'Berço', valor: (i) => i.berco_depois },
          { nome: 'Entrada estimada antes', valor: (i) => momentoOuNada(i.entrada_antes) },
          { nome: 'Entrada estimada agora', valor: (i) => momentoOuNada(i.entrada_depois) },
          {
            nome: 'Diferença na saída',
            valor: (i) => (i.atraso_h === 0 ? 'Igual' : diferenca(i.atraso_h)),
          },
          ...(comCusto
            ? [
                {
                  nome: 'Diferença na demurrage',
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
  valor === null ? 'Não se aplica' : diferencaEmDolares(valor)

function SobreOCusto() {
  return (
    <p className="max-w-prose text-sm text-suave">
      O custo é uma estimativa com o prazo e o valor que você informou. Conta as horas corridas da
      chegada à saída, sem descontar chuva, feriados nem atrasos por culpa do próprio navio, que o
      contrato pode excluir. Porta-contêineres ficam de fora: fazem linha regular, sem estadia
      combinada.
    </p>
  )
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
        O atraso se confirmou? Atualize a previsão de chegada para{' '}
        <strong>{momento(novaChegada)}</strong>, e o plano de berços é recalculado.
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
                avisar('Previsão de chegada atualizada.')
              },
            },
          )
        }
      >
        Atualizar previsão de chegada
      </Botao>
    </div>
  )
}
