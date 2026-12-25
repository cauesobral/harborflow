import { screen, waitFor, within } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { beforeEach, expect, test } from 'vitest'
import type { Cenario, Plano, Simulacao } from '@/api/cliente'
import { abrir } from '@/testes/abrir'
import { API, servidor, visitante } from '@/testes/servidor'

const ocupacao = (navio: string) => ({
  escala_id: navio,
  navio,
  inicio: '2026-12-24T12:00:00Z',
  fim: '2026-12-24T18:00:00Z',
  atracado: false,
})
const plano: Plano = {
  calculado_em: '2026-12-24T12:00:00Z',
  bercos: [
    {
      id: 'b1',
      identificador: 'B1',
      em_manutencao: false,
      ocupacoes: [ocupacao('Aurora'), ocupacao('Cometa')],
    },
  ],
  sem_berco: [],
}
const cenario = (campos: Partial<Cenario> = {}): Cenario => ({
  outros_atrasados: 0,
  atraso_total_h: 0,
  demurrage: null,
  plano,
  impactos: [],
  ...campos,
})
const impacto = (navio: string, atraso_h: number, berco_depois = 'B1') => ({
  escala_id: navio,
  navio,
  berco_antes: 'B1',
  berco_depois,
  entrada_antes: '2026-12-24T12:00:00Z',
  entrada_depois: '2026-12-24T18:00:00Z',
  atraso_h,
  demurrage: 5000,
})

let consultas: URLSearchParams[]

function comSimulacao(campos: Partial<Simulacao> = {}) {
  servidor.use(
    http.get(`${API}/portos/santos/plano/simulacao`, ({ request }) => {
      consultas.push(new URL(request.url).searchParams)
      return HttpResponse.json({
        nova_chegada: null,
        mantido: cenario(),
        ajustado: null,
        ...campos,
      })
    }),
  )
}

beforeEach(() => {
  consultas = []
  servidor.use(http.get(`${API}/portos/santos/plano`, () => HttpResponse.json(plano)))
})

test('compara manter com ajustar o plano e sugere outro berço', async () => {
  comSimulacao({
    mantido: cenario({
      outros_atrasados: 1,
      atraso_total_h: 12,
      demurrage: 10_000,
      impactos: [impacto('Aurora', 6), impacto('Cometa', 6)],
    }),
    ajustado: cenario({
      atraso_total_h: 6,
      demurrage: 5000,
      impactos: [impacto('Aurora', 6), impacto('Cometa', 0, 'B2')],
    }),
  })
  const usuario = abrir('/portos/santos/plano')

  await usuario.click(await screen.findByRole('link', { name: 'Simular atraso' }))
  await usuario.click(await screen.findByRole('button', { name: 'Preencher custo com um exemplo' }))
  await usuario.click(screen.getByRole('button', { name: 'Simular' }))

  expect(
    await screen.findByRole('heading', { name: 'Sem mudar o plano, mais 1 navio atrasa' }),
  ).toBeVisible()
  expect(Object.fromEntries(consultas[0] ?? [])).toEqual({
    escala_id: 'Aurora',
    atraso_h: '6',
    estadia_h: '72',
    demurrage_por_dia: '20000',
  })
  expect(screen.getByRole('radio', { name: /Ajustar o plano/ })).toBeChecked()
  expect(screen.getByText(/Cometa, do B1 para o B2/)).toBeVisible()

  await usuario.click(screen.getByRole('radio', { name: /Manter o plano/ }))
  expect(screen.queryByText(/Cometa, do B1 para o B2/)).not.toBeInTheDocument()
  const cometa = within(screen.getByRole('table')).getByRole('row', { name: /Cometa/ })
  expect(cometa).toHaveTextContent('+6 h')
  expect(cometa).toHaveTextContent(/\+US\$\s5\.000/)
})

test('pede a estadia e o valor juntos', async () => {
  comSimulacao()
  const usuario = abrir('/portos/santos/plano/simulacao')

  await usuario.type(await screen.findByLabelText('Estadia combinada (h)'), '72')
  await usuario.click(screen.getByRole('button', { name: 'Simular' }))

  expect(await screen.findByText('Informe também o valor.')).toBeVisible()
  expect(consultas).toEqual([])
})

test('o operador aplica a nova chegada', async () => {
  comSimulacao({
    nova_chegada: '2026-12-25T12:00:00Z',
    mantido: cenario({ atraso_total_h: 6, impactos: [impacto('Aurora', 6)] }),
  })
  let corpo: unknown
  servidor.use(
    http.patch(`${API}/portos/santos/escalas/Aurora`, async ({ request }) => {
      corpo = await request.json()
      return HttpResponse.json({})
    }),
  )
  const usuario = abrir('/portos/santos/plano/simulacao?navio=Aurora&atraso=6')

  await usuario.click(await screen.findByRole('button', { name: 'Atualizar previsão de chegada' }))

  expect(await screen.findByText('Previsão de chegada atualizada.')).toBeVisible()
  expect(corpo).toEqual({ chegada_prevista: '2026-12-25T12:00:00Z' })
  await waitFor(() =>
    expect(screen.queryByRole('heading', { name: /O atraso não prejudica/ })).toBeNull(),
  )
})

test('o visitante simula, mas não aplica', async () => {
  servidor.use(http.get(`${API}/sessao`, () => HttpResponse.json(visitante)))
  comSimulacao({ nova_chegada: '2026-12-25T12:00:00Z' })
  abrir('/portos/santos/plano/simulacao?navio=Aurora&atraso=6')

  expect(await screen.findByRole('heading', { name: /a espera por berço absorve/ })).toBeVisible()
  expect(screen.queryByRole('button', { name: /Atualizar previsão/ })).toBeNull()
})
