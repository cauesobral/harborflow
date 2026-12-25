import i18next, { t } from 'i18next'
import type {
  Anuente,
  Evento,
  MotivoDaParada,
  Politica,
  TipoCarga,
  TipoDeAtracacao,
} from '@/api/cliente'
import { porIdioma } from '@/idiomas'

const numero = (casas: number) =>
  porIdioma(
    (formato) =>
      new Intl.NumberFormat(formato, {
        minimumFractionDigits: casas,
        maximumFractionDigits: casas,
      }),
  )
const uma = numero(1)
const duas = numero(2)
const inteiro = numero(0)

export const naoInformado = () => t('geral.naoInformado')

export const metros = (valor: number | null) =>
  valor === null ? naoInformado() : t('formatos.metros', { valor: uma().format(valor) })
export const metrosExatos = (valor: number) => t('formatos.metros', { valor: duas().format(valor) })
export const decimal = (valor: number) => uma().format(valor)
/** Uma quantidade sem casas decimais, com o separador de milhar do idioma. */
export const quantidade = (valor: number) => inteiro().format(valor)
export const comprimento = (valor: number | null) =>
  valor === null ? naoInformado() : t('formatos.metros', { valor: quantidade(valor) })
export const horas = (valor: number) =>
  valor < 1 ? t('formatos.menosDeUmaHora') : t('formatos.horas', { valor: quantidade(valor) })
export const duracao = (valor: number | null) =>
  valor === null ? t('formatos.semRegistro') : t('formatos.horas', { valor: uma().format(valor) })

const comSinal = porIdioma(
  (formato) =>
    new Intl.NumberFormat(formato, { maximumFractionDigits: 1, signDisplay: 'exceptZero' }),
)
const dolar = porIdioma(
  (formato) =>
    new Intl.NumberFormat(formato, {
      style: 'currency',
      currency: 'USD',
      maximumFractionDigits: 0,
      signDisplay: 'exceptZero',
    }),
)
/** Em árabe, sem isto o sinal iria para depois do número, e o cifrão, para longe do "US". */
const emOrdem = (texto: string) =>
  i18next.dir() === 'rtl' ? `\u2066${texto.replace(/[\u200e\u200f]/g, '')}\u2069` : texto
export const diferenca = (valor: number) =>
  t('formatos.horas', { valor: emOrdem(comSinal().format(valor)) })
export const diferencaEmDolares = (valor: number) => emOrdem(dolar().format(valor))

/** Valor de um campo `datetime-local`, no fuso de quem usa. */
export function paraCampo(data: Date): string {
  const local = new Date(data.getTime() - data.getTimezoneOffset() * 60_000)
  return local.toISOString().slice(0, 16)
}
export const doCampo = (valor: string) => new Date(valor).toISOString()

const dataHora = porIdioma(
  (formato) => new Intl.DateTimeFormat(formato, { dateStyle: 'short', timeStyle: 'short' }),
)
export const momento = (iso: string) => dataHora().format(new Date(iso))
/** Para os horários que o porto nem sempre publica. */
export const momentoOuNada = (iso: string | null) => (iso ? momento(iso) : naoInformado())

/** Em Paranaguá, os berços são só números. Os que têm nome aparecem como o porto os escreve. */
export const nomeDoBerco = (identificador: string) =>
  /^\d/.test(identificador) ? t('formatos.berco', { nome: identificador }) : identificador

const soData = porIdioma(
  (formato) => new Intl.DateTimeFormat(formato, { dateStyle: 'short', timeZone: 'UTC' }),
)
/** Um dia sem hora, como 2026-12-24: lido e escrito em UTC, para não mudar com o fuso. */
export const dia = (iso: string) => soData().format(new Date(iso))

/** Os nomes juntos em uma frase: "A, B e C". */
const lista = porIdioma((formato) => new Intl.ListFormat(formato))
export const enumerar = (nomes: string[]) => lista().format(nomes)

export const TIPOS_DE_CARGA = [
  'CONTEINERES',
  'GRANEL_SOLIDO',
  'GRANEL_LIQUIDO',
  'CARGA_GERAL',
] as const satisfies TipoCarga[]
export const nomeDaCarga = (tipo: TipoCarga) => t(`cargas.${tipo}`)

export const nomeDoEvento = (evento: Evento) => t(`eventos.${evento}.nome`)
/** O que se faz para registrar o evento, para os botões. */
export const acaoDoEvento = (evento: Evento) => t(`eventos.${evento}.acao`)

export const MOTIVOS_DE_PARADA = [
  'CHUVA',
  'VENTO',
  'INFRAESTRUTURA_DO_PORTO',
  'EQUIPAMENTO',
  'FALTA_DE_CARGA',
  'OUTRO',
] as const satisfies MotivoDaParada[]
export const nomeDoMotivo = (motivo: MotivoDaParada) => t(`motivosDeParada.${motivo}`)

/** Por extenso, para os rótulos. Nos valores, `volume` usa "t". */
export const unidadeDaCarga = (tipo: TipoCarga) =>
  tipo === 'CONTEINERES' ? t('geral.unidades') : t('geral.toneladas')

/** `estimado` marca a quantidade que o sistema calculou, e não o porto. */
export const volume = (valor: number, tipo: TipoCarga, estimado = false) => {
  const total = quantidade(valor)
  const texto =
    tipo === 'CONTEINERES'
      ? `${total} ${t('geral.unidades')}`
      : t('formatos.toneladas', { valor: total })
  return estimado ? t('formatos.estimado', { valor: texto }) : texto
}

/** Da maior para a menor prioridade. */
export const TIPOS_DE_ATRACACAO = [
  'IMEDIATA',
  'PREFERENCIAL',
  'PRIORITARIA',
  'SEQUENCIAL',
] as const satisfies TipoDeAtracacao[]
export const nomeDoTipoDeAtracacao = (tipo: TipoDeAtracacao) => t(`tiposDeAtracacao.${tipo}`)

/** Órgãos que liberam a escala antes da atracação. */
export const ANUENTES = [
  'ANVISA',
  'AUTORIDADE_PORTUARIA',
  'MARINHA',
  'POLICIA_FEDERAL',
  'RECEITA_FEDERAL',
  'VIGIAGRO',
] as const satisfies Anuente[]
export const nomeDoAnuente = (orgao: Anuente) => t(`anuentes.${orgao}`)

export const POLITICAS = ['TIPO_DE_ATRACACAO', 'ORDEM_DE_CHEGADA'] as const satisfies Politica[]
export const nomeDaPolitica = (politica: Politica) => t(`politicas.${politica}.nome`)
