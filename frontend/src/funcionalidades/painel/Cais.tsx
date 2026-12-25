import { t } from 'i18next'
import { type RefObject, useRef, useState } from 'react'
import type { Berco, EscalaNaFila, Painel } from '@/api/cliente'
import { AbasDeEscolha } from '@/componentes/AbasDeEscolha'
import { metros, metrosExatos } from '@/componentes/formatos'
import { type AoRegistrar, estaLivre, NomeDoBerco, ProximoPasso, SituacaoDoBerco } from './berco'
import { GradeDosBercos } from './GradeDosBercos'
import { useFaixaVisivel, useVisaoDoCais } from './visaoDoCais'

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
  aoRegistrar: AoRegistrar
}

/** Os berços do porto, em desenho ou em grade. A escolha vale para as próximas visitas. */
export function Cais({ painel, sugerido, aoRegistrar }: Props) {
  const { bercos, sugestao } = painel
  const [visao, setVisao] = useVisaoDoCais()
  const [soLivres, setSoLivres] = useState(false)
  const desenho = useRef<HTMLElement>(null)
  const livres = bercos.filter(estaLivre)
  const mostrados = soLivres ? livres : bercos
  const faixa = useFaixaVisivel(desenho, mostrados.length, visao)

  return (
    <section aria-label={t('cais.titulo')} className="bg-creme">
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 px-5 pb-3 [--fundo-da-aba:white]">
        <div className="flex flex-wrap gap-x-6 gap-y-1">
          <AbasDeEscolha
            legenda={t('cais.visao')}
            escolhida={visao}
            opcoes={[
              { id: 'desenho', nome: t('cais.desenho') },
              { id: 'grade', nome: t('cais.grade') },
            ]}
            aoEscolher={setVisao}
          />
          <AbasDeEscolha
            legenda={t('cais.quais')}
            escolhida={soLivres ? 'livres' : 'todos'}
            opcoes={[
              { id: 'todos', nome: t('cais.todos', { total: bercos.length }) },
              { id: 'livres', nome: t('cais.livres', { total: livres.length }) },
            ]}
            aoEscolher={(quais) => setSoLivres(quais === 'livres')}
          />
        </div>
        {visao === 'desenho' && faixa.rola && (
          <div className="flex items-center gap-2 text-suave">
            {t('cais.visiveis', { ...faixa, total: mostrados.length })}
            <Seta sentido={-1} parada={faixa.primeiro === 1} desenho={desenho} />
            <Seta sentido={1} parada={faixa.ultimo === mostrados.length} desenho={desenho} />
          </div>
        )}
      </div>
      {mostrados.length === 0 ? (
        <p className="px-5 pb-5 text-suave">{t('cais.nenhumLivre')}</p>
      ) : visao === 'grade' ? (
        <GradeDosBercos
          bercos={mostrados}
          sugestao={sugestao}
          sugerido={sugerido}
          aoRegistrar={aoRegistrar}
        />
      ) : (
        <Desenho
          ref={desenho}
          painel={painel}
          bercos={mostrados}
          sugerido={sugerido}
          aoRegistrar={aoRegistrar}
        />
      )}
    </section>
  )
}

function Seta({
  sentido,
  parada,
  desenho,
}: {
  sentido: 1 | -1
  parada: boolean
  desenho: RefObject<HTMLElement | null>
}) {
  return (
    <button
      type="button"
      aria-label={sentido === 1 ? t('cais.proximos') : t('cais.anteriores')}
      disabled={parada}
      onClick={() => {
        const area = desenho.current
        if (!area) return
        // Em árabe, o próximo berço fica à esquerda
        const paraOFim = getComputedStyle(area).direction === 'rtl' ? -1 : 1
        area.scrollBy({ left: sentido * paraOFim * area.clientWidth })
      }}
      className="grid size-11 place-items-center rounded-md bg-white text-tinta ring-[1.5px] ring-suave ring-inset hover:bg-creme disabled:opacity-40"
    >
      <svg
        aria-hidden="true"
        viewBox="0 0 12 20"
        className="h-4 fill-none stroke-2 stroke-current rtl:-scale-x-100"
      >
        <path
          strokeLinecap="round"
          strokeLinejoin="round"
          d={sentido === 1 ? 'm2 2 8 8-8 8' : 'm10 2-8 8 8 8'}
        />
      </svg>
    </button>
  )
}

/** Corte do cais: cada navio aparece em escala de calado e comprimento sobre a profundidade. */
function Desenho({
  ref,
  painel,
  bercos,
  sugerido,
  aoRegistrar,
}: Props & { ref: RefObject<HTMLElement | null>; bercos: Berco[] }) {
  const { mare, porto, sugestao } = painel
  const profundidade = mare?.profundidade_disponivel_m ?? porto.profundidade_canal_m
  const maiorComprimento = Math.max(
    ...painel.bercos.map((b) => b.escala?.navio.comprimento_m ?? 0),
    sugerido?.navio.comprimento_m ?? 0,
    MENOR_ESCALA_M,
  )
  const semMedidas = bercos.some(({ escala }) => escala && !temMedidas(escala))

  return (
    <>
      <section
        ref={ref}
        aria-label={t('cais.desenho')}
        // biome-ignore lint/a11y/noNoninteractiveTabindex: a região rola na horizontal pelo teclado
        tabIndex={0}
        className="snap-x overflow-x-auto motion-safe:scroll-smooth"
      >
        <ol
          className="relative grid min-w-fit"
          style={{ gridTemplateColumns: `repeat(${bercos.length}, minmax(8.5rem, 1fr))` }}
        >
          {bercos.map((berco) => {
            const previsto = sugestao?.berco_id === berco.id ? sugerido : undefined
            return (
              // As linhas são as da lista: o texto mais alto define onde o desenho de todos começa
              <li key={berco.id} className="group row-span-2 grid snap-start grid-rows-subgrid">
                <div className="border-linha px-3 pt-3 group-not-first:border-s">
                  <NomeDoBerco berco={berco} />
                  <SituacaoDoBerco berco={berco} previsto={previsto} />
                </div>
                <div className="relative">
                  <Corte
                    escala={berco.escala ?? previsto}
                    previsto={!berco.escala}
                    profundidade={profundidade}
                    maiorComprimento={maiorComprimento}
                  />
                  <ProximoPasso
                    berco={berco}
                    aoRegistrar={aoRegistrar}
                    className="absolute bottom-2.5 left-1/2 -translate-x-1/2 whitespace-nowrap"
                  />
                </div>
              </li>
            )
          })}
        </ol>
      </section>
      <p className="px-5 py-2 text-sm text-suave">
        {mare
          ? t('cais.comMare', {
              fundo: metrosExatos(profundidade),
              canal: metros(porto.profundidade_canal_m),
            })
          : t('cais.semMare', { canal: metros(profundidade) })}
        {semMedidas && ` ${t('cais.semMedidas')}`}
      </p>
    </>
  )
}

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
