import type { Evento, Politica, TipoCarga } from '@/api/cliente'

const numero = (casas: number) =>
  new Intl.NumberFormat('pt-BR', { minimumFractionDigits: casas, maximumFractionDigits: casas })
const uma = numero(1)
const duas = numero(2)
const inteiro = numero(0)
const dataHora = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' })

export const metros = (valor: number) => `${uma.format(valor)} m`
export const metrosExatos = (valor: number) => `${duas.format(valor)} m`
export const decimal = (valor: number) => uma.format(valor)
export const comprimento = (valor: number) => `${inteiro.format(valor)} m`
export const horas = (valor: number) => (valor < 1 ? 'menos de 1 h' : `${inteiro.format(valor)} h`)
export const duracao = (valor: number | null) =>
  valor === null ? 'Sem registro' : `${uma.format(valor)} h`

/** Valor de um campo `datetime-local`, no fuso de quem usa. */
export function paraCampo(data: Date): string {
  const local = new Date(data.getTime() - data.getTimezoneOffset() * 60_000)
  return local.toISOString().slice(0, 16)
}
export const doCampo = (valor: string) => new Date(valor).toISOString()

export const momento = (iso: string) => dataHora.format(new Date(iso))

export const CARGAS: Record<TipoCarga, string> = {
  CONTEINERES: 'Contêineres',
  GRANEL_SOLIDO: 'Granel sólido',
  GRANEL_LIQUIDO: 'Granel líquido',
  CARGA_GERAL: 'Carga geral',
}

/** Nome de cada evento e a ação que o registra. */
export const EVENTOS: Record<Evento, { nome: string; acao: string }> = {
  CHEGADA: { nome: 'Chegada', acao: 'Registrar chegada' },
  ATRACACAO: { nome: 'Atracação', acao: 'Atracar' },
  INICIO_DA_OPERACAO: { nome: 'Início da operação', acao: 'Iniciar operação' },
  FIM_DA_OPERACAO: { nome: 'Fim da operação', acao: 'Encerrar operação' },
  DESATRACACAO: { nome: 'Saída', acao: 'Registrar saída' },
}

export const TIPOS_DE_CARGA = Object.keys(CARGAS) as [TipoCarga, ...TipoCarga[]]

export const volume = (valor: number, tipo: TipoCarga) =>
  `${inteiro.format(valor)} ${tipo === 'CONTEINERES' ? 'unidades' : 't'}`

export const POLITICAS: Record<Politica, { nome: string; descricao: string }> = {
  ORDEM_DE_CHEGADA: {
    nome: 'Ordem de chegada',
    descricao: 'Quem chegou primeiro atraca primeiro.',
  },
  PRIORIDADE_DE_CARGA: {
    nome: 'Prioridade de carga',
    descricao: 'Granel líquido primeiro, depois granel sólido, contêineres e carga geral.',
  },
  MARE: {
    nome: 'Maré',
    descricao: 'Aproveita a água de agora: maior calado primeiro, bloqueados no fim.',
  },
}
