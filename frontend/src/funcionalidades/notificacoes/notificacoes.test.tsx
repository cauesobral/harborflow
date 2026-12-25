import { screen, within } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { beforeEach, expect, test } from 'vitest'
import type { Alertas } from '@/api/cliente'
import { momento } from '@/componentes/formatos'
import { abrir } from '@/testes/abrir'
import { API, servidor } from '@/testes/servidor'

const CHEGADA = '2026-12-26T10:00:00Z'
const SAIDA = '2026-12-27T08:00:00Z'

const conflito = (n: number): Alertas['conflitos'][number] => ({
  id: `conflito:b${n}:e${n}`,
  escala_id: `e${n}`,
  navio: `Navio ${n}`,
  berco: `B${n}`,
  chegada: CHEGADA,
  ocupante: 'Aurora',
  ocupante_sai_em: SAIDA,
  espera_h: 24,
})

const calado: Alertas['calados'][number] = {
  id: 'calado:e8:CANAL:14.2',
  escala_id: 'e8',
  navio: 'Fundo',
  calado_m: 14.2,
  maximo_m: 13.6,
  limitado_por: 'CANAL',
  passa_em: SAIDA,
}

const chegada: Alertas['chegadas'][number] = {
  id: 'chegada:e9',
  escala_id: 'e9',
  navio: 'Atrasado',
  de: CHEGADA,
  para: SAIDA,
  aplicada: true,
  arrastados: 2,
}

let alertas: Alertas

beforeEach(() => {
  alertas = { conflitos: [], calados: [], chegadas: [] }
  servidor.use(http.get(`${API}/portos/santos/alertas`, () => HttpResponse.json(alertas)))
})

test('mostra os alertas mesmo sem os relatórios e lembra o que já foi visto', async () => {
  alertas = { conflitos: [conflito(1)], calados: [calado], chegadas: [chegada] }
  const usuario = abrir('/portos/santos/painel')

  await usuario.click(await screen.findByRole('button', { name: 'Notificações, 3 novas' }))
  const lista = screen.getByRole('region', { name: 'Notificações' })
  expect(lista).toHaveTextContent(
    `Chega ao B1 em ${momento(CHEGADA)}, mas a saída do Aurora é estimada para ${momento(SAIDA)}. Espera estimada: 24 h.`,
  )
  expect(lista).toHaveTextContent(`o canal permite até 13,6 m. Passa a partir de ${momento(SAIDA)}`)
  expect(lista).toHaveTextContent(
    `Passou de ${momento(CHEGADA)} para ${momento(SAIDA)}. Atrasa outros 2 navios.`,
  )
  expect(screen.queryByRole('heading', { name: 'Relatórios' })).not.toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Notificações' })).toBeVisible()

  // Um alerta novo volta a contar; os já vistos, não. O navegador lembra ao reabrir o site
  alertas = { ...alertas, conflitos: [conflito(1), conflito(2)] }
  abrir('/portos/santos/painel')
  expect(await screen.findByRole('button', { name: 'Notificações, 1 nova' })).toBeVisible()
})

test('muitos alertas começam resumidos', async () => {
  alertas.calados = [{ ...calado, passa_em: null }]
  alertas.conflitos = Array.from({ length: 12 }, (_, i) => conflito(i + 1))
  const usuario = abrir('/portos/santos/painel')

  const sino = await screen.findByRole('button', { name: 'Notificações, 9+ novas' })
  await usuario.click(sino)
  expect(screen.getByText(/Mesmo na maré mais alta da previsão/)).toBeVisible()
  const grupo = screen.getByRole('region', { name: 'Conflito de berço' })
  expect(within(grupo).getAllByRole('listitem')).toHaveLength(3)
  await usuario.click(within(grupo).getByRole('button', { name: 'Mostrar mais 9' }))
  expect(within(grupo).getAllByRole('listitem')).toHaveLength(12)
})

test('mostra o que o porto informa de diferente e leva aos navios', async () => {
  alertas.chegadas = [{ ...chegada, aplicada: false, arrastados: 1 }]
  alertas.calados = [{ ...calado, limitado_por: 'BERCO', passa_em: null }]
  const usuario = abrir('/portos/santos/painel')

  await usuario.click(await screen.findByRole('button', { name: 'Notificações, 2 novas' }))
  const mudanca = screen.getByRole('region', { name: 'Mudança na chegada' })
  expect(mudanca).toHaveTextContent(
    `O porto informa ${momento(SAIDA)}; aqui está ${momento(CHEGADA)}. Atrasa outro navio.`,
  )
  expect(screen.getByText(/Os berços que servem ao navio aceitam até 13,6 m/)).toBeVisible()
  await usuario.click(within(mudanca).getByRole('link', { name: 'Abrir os navios' }))
  expect(await screen.findByRole('heading', { level: 1, name: 'Navios' })).toBeVisible()
  expect(screen.queryByRole('region', { name: 'Notificações' })).not.toBeInTheDocument()
})

test('avisa quando não consegue buscar os alertas', async () => {
  servidor.use(
    http.get(`${API}/portos/santos/alertas`, () => new HttpResponse(null, { status: 404 })),
  )
  const usuario = abrir('/portos/santos/painel')
  await usuario.click(await screen.findByRole('button', { name: 'Notificações' }))
  expect(await screen.findByText('Não foi possível buscar os alertas agora.')).toBeVisible()
})
