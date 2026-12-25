import { t } from 'i18next'
import { useSearchParams } from 'react-router'
import type { Situacao, TipoCarga } from '@/api/cliente'
import { TIPOS_DE_CARGA } from '@/componentes/formatos'

export type SituacaoNoHistorico = Exclude<Situacao, 'ESPERADA'>

export const SITUACOES = [
  'NA_FILA',
  'ATRACADA',
  'CONCLUIDA',
  'CANCELADA',
] as const satisfies SituacaoNoHistorico[]
export const nomeDaSituacao = (situacao: SituacaoNoHistorico) => t(`situacoes.${situacao}`)

export type Filtros = {
  situacao: SituacaoNoHistorico[]
  navio: string[]
  carga: TipoCarga[]
  berco: string[]
  /** Dias no formato AAAA-MM-DD, vazios quando não filtram. */
  de: string
  ate: string
}

const NOMES = ['situacao', 'navio', 'carga', 'berco', 'de', 'ate'] as const

/** Os filtros ficam no endereço: a página pode ser recarregada, compartilhada ou reaberta. */
export function useFiltros() {
  const [endereco, setEndereco] = useSearchParams()
  const filtros: Filtros = {
    situacao: SITUACOES.filter((s) => endereco.getAll('situacao').includes(s)),
    navio: endereco.getAll('navio'),
    carga: endereco.getAll('carga').filter((c): c is TipoCarga => TIPOS.has(c)),
    berco: endereco.getAll('berco'),
    de: dia(endereco.get('de')),
    ate: dia(endereco.get('ate')),
  }
  return {
    filtros,
    pagina: Math.max(1, Math.trunc(Number(endereco.get('pagina'))) || 1),
    filtrando: NOMES.some((nome) => filtros[nome].length > 0),
    /** Volta à primeira página, porque a atual pode não existir com o novo filtro. */
    filtrar: (mudanca: Partial<Filtros>) => {
      const novo = new URLSearchParams()
      for (const nome of NOMES) {
        for (const valor of [mudanca[nome] ?? filtros[nome]].flat()) {
          if (valor) novo.append(nome, valor)
        }
      }
      setEndereco(novo, { replace: true })
    },
    limpar: () => setEndereco({}, { replace: true }),
    irPara: (pagina: number) =>
      setEndereco((atual) => {
        const novo = new URLSearchParams(atual)
        novo.set('pagina', String(pagina))
        return novo
      }),
  }
}

/** Se o fim do período vem antes do começo. */
export const invertido = ({ de, ate }: Pick<Filtros, 'de' | 'ate'>) =>
  de !== '' && ate !== '' && ate < de

/** Para a API, o período começa à zero hora do primeiro dia e vai até o fim do último. */
export function paraConsulta({ de, ate, ...listas }: Filtros) {
  return {
    ...listas,
    de: de ? meiaNoite(de).toISOString() : undefined,
    ate: ate ? meiaNoite(ate, 1).toISOString() : undefined,
  }
}

const TIPOS: ReadonlySet<string> = new Set(TIPOS_DE_CARGA)

const dia = (valor: string | null) =>
  valor && /^\d{4}-\d{2}-\d{2}$/.test(valor) && !Number.isNaN(meiaNoite(valor).getTime())
    ? valor
    : ''

/** Meia-noite no fuso de quem usa. `new Date('2026-12-24')` seria em UTC. */
function meiaNoite(dia: string, diasDepois = 0): Date {
  const data = new Date(`${dia}T00:00`)
  data.setDate(data.getDate() + diasDepois)
  return data
}
