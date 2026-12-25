import type { Plano } from '@/api/cliente'
import { momento, nomeDoBerco } from '@/componentes/formatos'

const HORA = 3_600_000
const DIA = 24 * HORA
const PIXELS_POR_HORA = 5
const COLUNA_DOS_BERCOS = 156
const dia = new Intl.DateTimeFormat('pt-BR', { day: '2-digit', month: '2-digit' })

/** Uma linha por berço. A tabela abaixo dela traz os mesmos dados em texto. */
export function LinhaDoTempo({ plano, destaque }: { plano: Plano; destaque?: string }) {
  const agora = Date.parse(plano.calculado_em)
  const comeco = new Date(agora).setHours(0, 0, 0, 0)
  const fins = plano.bercos.flatMap((berco) => berco.ocupacoes.map((o) => Date.parse(o.fim)))
  const dias = Math.max(Math.ceil((Math.max(...fins) - comeco) / DIA), 7)
  // Quem atracou antes de hoje aparece a partir do começo do dia
  const x = (instante: number) =>
    (Math.max(instante - comeco, 0) / HORA) * PIXELS_POR_HORA + COLUNA_DOS_BERCOS

  return (
    <div>
      <p className="mb-3 flex flex-wrap gap-x-6 gap-y-1 text-sm text-suave">
        <Legenda estilo={ATRACADO} texto="Atracado" />
        <Legenda estilo={PREVISTO} texto="Previsto" />
        {destaque && <Legenda estilo={`${PREVISTO} ${DESTACADO}`} texto="Navio simulado" />}
        <span className="flex items-center gap-2">
          <span className="h-4 w-0.75 bg-laranja" />
          Agora
        </span>
      </p>
      {/* biome-ignore lint/a11y/noNoninteractiveTabindex: a região rola na horizontal pelo teclado */}
      <section aria-label="Linha do tempo dos berços" tabIndex={0} className="overflow-x-auto">
        <div aria-hidden="true" className="relative" style={{ width: x(comeco + dias * DIA) }}>
          <div className="h-7 text-sm text-suave">
            {Array.from({ length: dias }, (_, i) => comeco + i * DIA).map((inicio) => (
              <span
                key={inicio}
                className="absolute inset-y-0 border-linha border-l pl-1.5"
                style={{ left: x(inicio) }}
              >
                {dia.format(inicio)}
              </span>
            ))}
          </div>
          {plano.bercos.map((berco) => (
            <div key={berco.id} className="relative h-11 border-linha border-t">
              <span
                className="sticky left-0 z-10 flex h-full items-center bg-white font-semibold font-titulo"
                style={{ width: COLUNA_DOS_BERCOS }}
              >
                <span className="inline-block first-letter:uppercase">
                  {nomeDoBerco(berco.identificador)}
                </span>
              </span>
              {berco.em_manutencao && (
                <span
                  className="absolute inset-y-0 flex items-center pl-1.5 text-sm text-suave"
                  style={{ left: COLUNA_DOS_BERCOS }}
                >
                  Em manutenção
                </span>
              )}
              {berco.ocupacoes.map(({ escala_id, navio, inicio, fim, atracado }) => {
                // Sem a hora em que atracou, a barra começa agora
                const esquerda = x(inicio ? Date.parse(inicio) : agora)
                return (
                  <span
                    key={escala_id}
                    title={`${navio}: ${inicio ? `de ${momento(inicio)} ` : ''}até ${momento(fim)}`}
                    className={`absolute inset-y-1.5 truncate rounded-sm px-1.5 text-sm/8 ${atracado ? ATRACADO : PREVISTO} ${escala_id === destaque ? DESTACADO : ''}`}
                    style={{ left: esquerda, width: Math.max(x(Date.parse(fim)) - esquerda, 4) }}
                  >
                    {navio}
                  </span>
                )
              })}
            </div>
          ))}
          <span className="absolute inset-y-0 w-0.75 bg-laranja" style={{ left: x(agora) }} />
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
