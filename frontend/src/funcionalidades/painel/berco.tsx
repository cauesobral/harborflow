import { t } from 'i18next'
import type { Berco, Escala, EscalaNaFila, Evento } from '@/api/cliente'
import { usePodeOperar } from '@/app/porto'
import { Botao } from '@/componentes/Botao'
import { acaoDoEvento, metros, nomeDoBerco } from '@/componentes/formatos'
import { NomeCortado } from '@/componentes/NomeCortado'

/** O que o desenho e a grade do cais mostram de cada berço, para dizerem sempre o mesmo. */

export type AoRegistrar = (escala: Escala, evento: Evento) => void

export const estaLivre = ({ escala, ocupado_por, em_manutencao }: Berco) =>
  !escala && !ocupado_por && !em_manutencao

export function NomeDoBerco({ berco }: { berco: Berco }) {
  return (
    <span className="inline-block font-semibold font-titulo first-letter:uppercase">
      {nomeDoBerco(berco.identificador)}
    </span>
  )
}

export function SituacaoDoBerco({ berco, previsto }: { berco: Berco; previsto?: EscalaNaFila }) {
  const navio = (berco.escala ?? previsto)?.navio.nome ?? berco.ocupado_por
  return (
    <>
      <span
        className={`block max-w-full text-sm ${navio ? 'font-semibold font-titulo' : 'text-suave'}`}
      >
        <NomeCortado>
          {navio ?? (berco.em_manutencao ? t('geral.emManutencao') : t('geral.livre'))}
        </NomeCortado>
      </span>
      <span className="block min-h-5 text-sm text-suave">
        {berco.escala
          ? descreverCalado(berco.escala.calado_m)
          : previsto
            ? t('cais.sugerida')
            : berco.ocupado_por && t('cais.semCarga')}
      </span>
    </>
  )
}

const descreverCalado = (calado: number | null) =>
  calado === null ? t('cais.caladoNaoInformado') : t('cais.calado', { calado: metros(calado) })

export function ProximoPasso({
  berco: { escala },
  aoRegistrar,
  className,
}: {
  berco: Berco
  aoRegistrar: AoRegistrar
  className: string
}) {
  const podeOperar = usePodeOperar()
  const evento = escala?.proximos_eventos[0]
  if (!podeOperar || !escala || !evento) return null
  return (
    <Botao
      variante="secundario"
      tamanho="pequeno"
      className={className}
      aria-label={`${acaoDoEvento(evento)}: ${escala.navio.nome}`}
      onClick={() => aoRegistrar(escala, evento)}
    >
      {acaoDoEvento(evento)}
    </Botao>
  )
}
