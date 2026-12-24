import type { Politica, TipoCarga } from '@/api/cliente'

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
export const momento = (iso: string) => dataHora.format(new Date(iso))

export const CARGAS: Record<TipoCarga, string> = {
  CONTEINERES: 'Contêineres',
  GRANEL: 'Granel',
  PETROLEO: 'Petróleo',
}

export const TIPOS_DE_CARGA = Object.keys(CARGAS) as TipoCarga[]

export const volume = (valor: number, tipo: TipoCarga) =>
  `${inteiro.format(valor)} ${tipo === 'CONTEINERES' ? 'unidades' : 't'}`

export const POLITICAS: Record<Politica, { nome: string; descricao: string }> = {
  ORDEM_DE_CHEGADA: {
    nome: 'Ordem de chegada',
    descricao: 'Quem chegou primeiro atraca primeiro.',
  },
  PRIORIDADE_DE_CARGA: {
    nome: 'Prioridade de carga',
    descricao: 'Petróleo primeiro, depois granel e contêineres.',
  },
  MARE: {
    nome: 'Maré',
    descricao: 'Aproveita a água de agora: maior calado primeiro, bloqueados no fim.',
  },
}
