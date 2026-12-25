import { t } from 'i18next'
import { useRef } from 'react'
import type { Plano } from '@/api/cliente'
import { momento, nomeDoBerco } from '@/componentes/formatos'
import { NomeCortado } from '@/componentes/NomeCortado'
import { porIdioma } from '@/idiomas'

const DIA = 24 * 3_600_000
const PIXELS_POR_HORA = 5
const COLUNA_DOS_BERCOS = 156
const DEPOIS_DA_COLUNA = `(100% - ${COLUNA_DOS_BERCOS}px)`
const diaEMes = porIdioma(
  (formato) => new Intl.DateTimeFormat(formato, { day: '2-digit', month: '2-digit' }),
)

/** Uma linha por berço. A tabela abaixo dela traz os mesmos dados em texto. */
export function LinhaDoTempo({ plano, destaque }: { plano: Plano; destaque?: string }) {
  const agora = Date.parse(plano.calculado_em)
  const comeco = new Date(agora).setHours(0, 0, 0, 0)
  const fins = plano.bercos.flatMap((berco) => berco.ocupacoes.map((o) => Date.parse(o.fim)))
  const dias = Math.max(Math.ceil((Math.max(...fins) - comeco) / DIA), 7)
  const inicioDosDias = Array.from({ length: dias }, (_, i) => comeco + i * DIA)
  // Em parte do período, para o desenho ocupar a tela toda quando ela for mais larga que ele.
  // Quem atracou antes de hoje aparece a partir do começo do dia
  const parte = (instante: number) => Math.max(instante - comeco, 0) / (dias * DIA)
  const x = (instante: number) =>
    `calc(${COLUNA_DOS_BERCOS}px + ${DEPOIS_DA_COLUNA} * ${parte(instante)})`
  const larguraMinima = COLUNA_DOS_BERCOS + dias * 24 * PIXELS_POR_HORA
  const datas = useRef<HTMLDivElement>(null)

  return (
    <div>
      <p className="mb-3 flex flex-wrap gap-x-6 gap-y-1 text-sm text-suave">
        <Legenda estilo={ATRACADO} texto={t('situacoes.ATRACADA')} />
        <Legenda estilo={PREVISTO} texto={t('plano.previsto')} />
        {destaque && (
          <Legenda estilo={`${PREVISTO} ${DESTACADO}`} texto={t('plano.navioSimulado')} />
        )}
        <span className="flex items-center gap-2">
          <span className="h-4 w-0.75 bg-laranja" />
          {t('plano.agora')}
        </span>
      </p>
      {/* Fora da área que rola para o lado: dentro dela, as datas não ficariam presas no alto */}
      <div ref={datas} aria-hidden="true" className="sticky top-0 z-15 overflow-hidden bg-white">
        <div className="relative h-7 text-sm text-suave" style={{ minWidth: larguraMinima }}>
          {inicioDosDias.map((inicio) => (
            <span
              key={inicio}
              className="absolute inset-y-0 border-linha border-s ps-1.5"
              style={{ insetInlineStart: x(inicio) }}
            >
              {diaEMes().format(inicio)}
            </span>
          ))}
          <span
            className="sticky start-0 block h-full bg-white"
            style={{ width: COLUNA_DOS_BERCOS }}
          />
        </div>
      </div>
      <section
        aria-label={t('plano.linhaDoTempo')}
        // biome-ignore lint/a11y/noNoninteractiveTabindex: a região rola na horizontal pelo teclado
        tabIndex={0}
        className="overflow-x-auto"
        onScroll={(e) => datas.current?.scrollTo({ left: e.currentTarget.scrollLeft })}
      >
        <div aria-hidden="true" className="relative" style={{ minWidth: larguraMinima }}>
          {inicioDosDias.map((inicio) => (
            <span
              key={inicio}
              className="absolute inset-y-0 border-linha border-s"
              style={{ insetInlineStart: x(inicio) }}
            />
          ))}
          {plano.bercos.map((berco) => (
            <div key={berco.id} className="relative h-11 border-linha border-t">
              <span
                className="sticky start-0 z-10 flex h-full items-center bg-white font-semibold font-titulo"
                style={{ width: COLUNA_DOS_BERCOS }}
              >
                <span className="inline-block first-letter:uppercase">
                  {nomeDoBerco(berco.identificador)}
                </span>
              </span>
              {berco.em_manutencao && (
                <span
                  className="absolute inset-y-0 flex items-center ps-1.5 text-sm text-suave"
                  style={{ insetInlineStart: COLUNA_DOS_BERCOS }}
                >
                  {t('geral.emManutencao')}
                </span>
              )}
              {berco.ocupacoes.map(({ escala_id, navio, inicio, fim, atracado }) => {
                // Sem a hora em que atracou, a barra começa agora
                const entrada = inicio ? Date.parse(inicio) : agora
                const duracao = parte(Date.parse(fim)) - parte(entrada)
                return (
                  <span
                    key={escala_id}
                    title={
                      inicio
                        ? t('plano.de', { navio, inicio: momento(inicio), fim: momento(fim) })
                        : t('plano.ate', { navio, fim: momento(fim) })
                    }
                    className={`absolute inset-y-1.5 overflow-hidden rounded-sm px-1.5 text-sm/8 ${atracado ? ATRACADO : PREVISTO} ${escala_id === destaque ? DESTACADO : ''}`}
                    style={{
                      insetInlineStart: x(entrada),
                      width: `max(4px, ${DEPOIS_DA_COLUNA} * ${duracao})`,
                    }}
                  >
                    <NomeCortado>{navio}</NomeCortado>
                  </span>
                )
              })}
            </div>
          ))}
          <span
            className="absolute inset-y-0 w-0.75 bg-laranja"
            style={{ insetInlineStart: x(agora) }}
          />
        </div>
      </section>
    </div>
  )
}

const ATRACADO = 'bg-marrom text-white'
const PREVISTO = 'bg-agua text-tinta ring-1 ring-agua-funda ring-inset'
const DESTACADO = 'outline-3 outline-laranja'

function Legenda({ estilo, texto }: { estilo: string; texto: string }) {
  return (
    <span className="flex items-center gap-2">
      <span className={`h-4 w-6 rounded-sm ${estilo}`} />
      {texto}
    </span>
  )
}
