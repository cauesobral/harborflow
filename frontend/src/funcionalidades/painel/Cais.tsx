import type { Berco, Escala, EscalaNaFila, Evento, Painel } from '@/api/cliente'
import { usePodeOperar } from '@/app/porto'
import { Botao } from '@/componentes/Botao'
import { EVENTOS, metros, metrosExatos, nomeDoBerco } from '@/componentes/formatos'

// Medidas do desenho, em pixels. A altura é fixa e a escala vertical acompanha a profundidade.
const AR = 58
const AGUA = 150
const LEITO = 56
const ALTURA = AR + AGUA + LEITO
const LARGURA = 140
const MARGEM = 10
// Se só há navios pequenos no cais, eles não aparecem enormes
const MENOR_ESCALA_M = 300

type Props = {
  painel: Painel
  sugerido?: EscalaNaFila
  aoRegistrar: (escala: Escala, evento: Evento) => void
}

/** Corte do cais: cada navio aparece em escala de calado e comprimento sobre a profundidade. */
export function Cais({ painel, sugerido, aoRegistrar }: Props) {
  const podeOperar = usePodeOperar()
  const { bercos, mare, porto, sugestao } = painel
  const profundidade = mare?.profundidade_disponivel_m ?? porto.profundidade_canal_m
  const maiorComprimento = Math.max(
    ...bercos.map((b) => b.escala?.navio.comprimento_m ?? 0),
    sugerido?.navio.comprimento_m ?? 0,
    MENOR_ESCALA_M,
  )
  const semMedidas = bercos.some(({ escala }) => escala && !temMedidas(escala))

  return (
    // biome-ignore lint/a11y/noNoninteractiveTabindex: a região rola na horizontal pelo teclado
    <section aria-label="Cais" tabIndex={0} className="overflow-x-auto bg-creme">
      <ol
        className="relative grid min-w-fit"
        style={{ gridTemplateColumns: `repeat(${bercos.length}, minmax(8.5rem, 1fr))` }}
      >
        {bercos.map((berco) => {
          const previsto = sugestao?.berco_id === berco.id ? sugerido : undefined
          return (
            // As linhas são as da lista: o texto mais alto define onde o desenho de todos começa
            <li key={berco.id} className="group row-span-2 grid grid-rows-subgrid">
              <CabecalhoDoBerco berco={berco} previsto={previsto} />
              <div className="relative">
                <Corte
                  escala={berco.escala ?? previsto}
                  previsto={!berco.escala}
                  profundidade={profundidade}
                  maiorComprimento={maiorComprimento}
                />
                {podeOperar && berco.escala && (
                  <ProximoPasso escala={berco.escala} aoRegistrar={aoRegistrar} />
                )}
              </div>
            </li>
          )
        })}
      </ol>
      <p className="sticky left-0 w-fit px-5 py-2 text-sm text-suave">
        {mare
          ? `A linha tracejada marca o fundo, a ${metrosExatos(profundidade)}: canal de ${metros(porto.profundidade_canal_m)} mais a maré.`
          : `Sem previsão de maré. O fundo aparece na profundidade do canal, ${metros(profundidade)}.`}
        {semMedidas &&
          ' Em tom claro, os navios de que o porto não informa o comprimento ou o calado: o tamanho deles no desenho é só ilustrativo.'}
      </p>
    </section>
  )
}

function ProximoPasso({
  escala,
  aoRegistrar,
}: {
  escala: Escala
  aoRegistrar: Props['aoRegistrar']
}) {
  const [evento] = escala.proximos_eventos
  if (!evento) return null
  return (
    <Botao
      variante="secundario"
      tamanho="pequeno"
      className="absolute bottom-2.5 left-1/2 -translate-x-1/2 whitespace-nowrap"
      aria-label={`${EVENTOS[evento].acao}: ${escala.navio.nome}`}
      onClick={() => aoRegistrar(escala, evento)}
    >
      {EVENTOS[evento].acao}
    </Botao>
  )
}

function CabecalhoDoBerco({ berco, previsto }: { berco: Berco; previsto?: EscalaNaFila }) {
  const navio = (berco.escala ?? previsto)?.navio.nome ?? berco.ocupado_por
  return (
    <div className="border-linha px-3 pt-3 font-semibold font-titulo group-not-first:border-l">
      <span className="inline-block first-letter:uppercase">
        {nomeDoBerco(berco.identificador)}
      </span>
      <span className={`block truncate text-sm ${navio ? '' : 'font-sans font-normal text-suave'}`}>
        {navio ?? (berco.em_manutencao ? 'Em manutenção' : 'Livre')}
      </span>
      <span className="block min-h-5 font-normal font-sans text-sm text-suave">
        {berco.escala
          ? descreverCalado(berco.escala.calado_m)
          : previsto
            ? 'atracação sugerida'
            : berco.ocupado_por && 'sem carga a operar'}
      </span>
    </div>
  )
}

const descreverCalado = (calado: number | null) =>
  calado === null ? 'calado não informado' : `calado de ${metros(calado)}`

type Desenhado = Pick<EscalaNaFila, 'navio' | 'calado_m'>

const temMedidas = ({ navio, calado_m }: Desenhado) =>
  navio.comprimento_m !== null && calado_m !== null

function Corte({
  escala,
  previsto,
  profundidade,
  maiorComprimento,
}: {
  escala?: Desenhado
  previsto: boolean
  profundidade: number
  maiorComprimento: number
}) {
  const fundo = AR + AGUA
  return (
    <svg
      aria-hidden="true"
      viewBox={`0 0 ${LARGURA} ${ALTURA}`}
      preserveAspectRatio="none"
      className="block w-[calc(100%+1px)]"
      style={{ height: ALTURA }}
    >
      <rect y={AR} width={LARGURA} height={AGUA + 6} className="fill-agua" />
      <path
        d={`M0 ${ALTURA}V${fundo + 4}Q${LARGURA / 4} ${fundo} ${LARGURA / 2} ${fundo + 3}T${LARGURA} ${fundo + 4}V${ALTURA}Z`}
        className="fill-leito"
      />
      <path
        d={`M0 ${fundo}H${LARGURA}`}
        className="stroke-agua-funda"
        strokeDasharray="6 6"
        vectorEffect="non-scaling-stroke"
      />
      {escala && (
        <path
          d={casco(
            (LARGURA - 2 * MARGEM) *
              Math.min(1, (escala.navio.comprimento_m ?? 200) / maiorComprimento),
            AGUA * Math.min(1, (escala.calado_m ?? profundidade / 2) / profundidade),
          )}
          vectorEffect="non-scaling-stroke"
          className={
            previsto
              ? 'fill-none stroke-2 stroke-laranja [stroke-dasharray:7_5]'
              : `fill-marrom stroke-none ${temMedidas(escala) ? '' : 'opacity-40'}`
          }
        />
      )}
    </svg>
  )
}

/** Silhueta do navio com a linha d'água em `AR`: casco, ponte de comando e carga no convés. */
function casco(largura: number, calado: number): string {
  const x = (LARGURA - largura) / 2
  const fim = x + largura
  const conves = AR - 20
  const quilha = AR + calado
  return [
    `M${x} ${conves}`,
    `H${x + 5}V${conves - 22}H${x + 20}V${conves}`,
    `H${x + 26}V${conves - 12}H${fim - 14}V${conves}H${fim}`,
    `L${fim - 9} ${quilha - 6}Q${fim - 10} ${quilha} ${fim - 17} ${quilha}`,
    `H${x + 12}Q${x + 6} ${quilha} ${x + 5} ${quilha - 6}Z`,
  ].join('')
}
