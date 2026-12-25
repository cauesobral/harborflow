import type {
  Anuente,
  Evento,
  MotivoDaParada,
  Politica,
  TipoCarga,
  TipoDeAtracacao,
} from '@/api/cliente'

const numero = (casas: number) =>
  new Intl.NumberFormat('pt-BR', { minimumFractionDigits: casas, maximumFractionDigits: casas })
const uma = numero(1)
const duas = numero(2)
const inteiro = numero(0)
const dataHora = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' })

export const NAO_INFORMADO = 'Não informado'

export const metros = (valor: number | null) =>
  valor === null ? NAO_INFORMADO : `${uma.format(valor)} m`
export const metrosExatos = (valor: number) => `${duas.format(valor)} m`
export const decimal = (valor: number) => uma.format(valor)
export const comprimento = (valor: number | null) =>
  valor === null ? NAO_INFORMADO : `${inteiro.format(valor)} m`
export const horas = (valor: number) => (valor < 1 ? 'menos de 1 h' : `${inteiro.format(valor)} h`)
export const duracao = (valor: number | null) =>
  valor === null ? 'Sem registro' : `${uma.format(valor)} h`

const comSinal = new Intl.NumberFormat('pt-BR', {
  maximumFractionDigits: 1,
  signDisplay: 'exceptZero',
})
const dolar = new Intl.NumberFormat('pt-BR', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
  signDisplay: 'exceptZero',
})
export const diferenca = (valor: number) => `${comSinal.format(valor)} h`
export const diferencaEmDolares = (valor: number) => dolar.format(valor)

/** Valor de um campo `datetime-local`, no fuso de quem usa. */
export function paraCampo(data: Date): string {
  const local = new Date(data.getTime() - data.getTimezoneOffset() * 60_000)
  return local.toISOString().slice(0, 16)
}
export const doCampo = (valor: string) => new Date(valor).toISOString()

export const momento = (iso: string) => dataHora.format(new Date(iso))
/** Para os horários que o porto nem sempre publica. */
export const momentoOuNada = (iso: string | null) => (iso ? momento(iso) : NAO_INFORMADO)

/** Em Paranaguá, os berços são só números. */
export const nomeDoBerco = (identificador: string) =>
  /^\d/.test(identificador) ? `berço ${identificador}` : identificador

/** Um dia sem hora, como 2026-12-24. Sem passar por Date, que o leria em UTC. */
export const dia = (iso: string) => iso.split('-').reverse().join('/')

export const CARGAS: Record<TipoCarga, string> = {
  CONTEINERES: 'Contêineres',
  GRANEL_SOLIDO: 'Granel sólido',
  GRANEL_LIQUIDO: 'Granel líquido',
  CARGA_GERAL: 'Carga geral',
}

/** Nome de cada evento e a ação que o registra. */
export const EVENTOS: Record<Evento, { nome: string; acao: string }> = {
  CHEGADA: { nome: 'Chegada', acao: 'Registrar chegada' },
  PERDA_DA_VEZ: { nome: 'Perda da vez', acao: 'Perdeu a vez' },
  ATRACACAO: { nome: 'Atracação', acao: 'Atracar' },
  MUDANCA_DE_BERCO: { nome: 'Mudança de berço', acao: 'Mudar de berço' },
  INICIO_DA_OPERACAO: { nome: 'Início da operação', acao: 'Iniciar operação' },
  PARADA: { nome: 'Parada', acao: 'Parar operação' },
  RETOMADA: { nome: 'Retomada', acao: 'Retomar operação' },
  FIM_DA_OPERACAO: { nome: 'Fim da operação', acao: 'Encerrar operação' },
  DESATRACACAO: { nome: 'Saída', acao: 'Registrar saída' },
}

export const MOTIVOS_DE_PARADA: Record<MotivoDaParada, string> = {
  CHUVA: 'Chuva',
  VENTO: 'Vento',
  INFRAESTRUTURA_DO_PORTO: 'Infraestrutura do porto',
  EQUIPAMENTO: 'Equipamento do terminal',
  FALTA_DE_CARGA: 'Falta de carga',
  OUTRO: 'Outro motivo',
}

export const TIPOS_DE_CARGA = Object.keys(CARGAS) as [TipoCarga, ...TipoCarga[]]

/** `estimado` marca a quantidade que o sistema calculou, e não o porto. */
export const volume = (valor: number, tipo: TipoCarga, estimado = false) =>
  `${inteiro.format(valor)} ${tipo === 'CONTEINERES' ? 'unidades' : 't'}${estimado ? ' (estimado)' : ''}`

/** Da maior para a menor prioridade. */
export const TIPOS_DE_ATRACACAO: Record<TipoDeAtracacao, string> = {
  IMEDIATA: 'Imediata',
  PREFERENCIAL: 'Preferencial',
  PRIORITARIA: 'Prioritária',
  SEQUENCIAL: 'Sequencial',
}

/** Órgãos que liberam a escala antes da atracação. */
export const ANUENTES: Record<Anuente, string> = {
  ANVISA: 'Anvisa',
  AUTORIDADE_PORTUARIA: 'Autoridade Portuária',
  MARINHA: 'Marinha',
  POLICIA_FEDERAL: 'Polícia Federal',
  RECEITA_FEDERAL: 'Receita Federal',
  VIGIAGRO: 'Vigiagro',
}

export const POLITICAS: Record<Politica, { nome: string; descricao: string }> = {
  TIPO_DE_ATRACACAO: {
    nome: 'Tipo de atracação',
    descricao:
      'Imediata, preferencial, prioritária e sequencial. No mesmo tipo, quem chegou antes.',
  },
  ORDEM_DE_CHEGADA: {
    nome: 'Ordem de chegada',
    descricao: 'Quem chegou primeiro atraca primeiro, qualquer que seja o tipo.',
  },
}
