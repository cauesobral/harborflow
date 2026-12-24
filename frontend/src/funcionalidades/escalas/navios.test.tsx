import { screen, within } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'
import { abrir } from '@/testes/abrir'
import { API, escala, servidor } from '@/testes/servidor'

const PORTO = `${API}/portos/santos`

test('valida e inclui um navio na fila', async () => {
  const fila = [escala('Aurora')]
  let enviado: unknown
  servidor.use(
    http.get(`${PORTO}/fila`, () => HttpResponse.json(fila)),
    http.post(`${PORTO}/escalas`, async ({ request }) => {
      enviado = await request.json()
      fila.push(escala('Boreal'))
      return HttpResponse.json(escala('Boreal'), { status: 201 })
    }),
  )
  const usuario = abrir('/portos/santos/navios')

  await usuario.click(await screen.findByRole('button', { name: 'Incluir navio' }))
  const janela = within(screen.getByRole('dialog'))
  await usuario.type(janela.getByLabelText('Calado (m)'), '-1')
  await usuario.click(janela.getByRole('button', { name: 'Incluir na fila' }))
  expect(await janela.findByText('Use um valor maior que zero.')).toBeVisible()
  expect(enviado).toBeUndefined()

  await usuario.type(janela.getByLabelText('Nome do navio'), 'Boreal')
  await usuario.type(janela.getByLabelText('Comprimento (m)'), '229.5')
  await usuario.clear(janela.getByLabelText('Calado (m)'))
  await usuario.type(janela.getByLabelText('Calado (m)'), '12.5')
  await usuario.selectOptions(janela.getByLabelText('Carga'), 'GRANEL')
  await usuario.type(janela.getByLabelText('Volume (toneladas)'), '70000')
  await usuario.type(janela.getByLabelText('Capacidade (toneladas)'), '80000')
  await usuario.click(janela.getByRole('button', { name: 'Incluir na fila' }))

  expect(await screen.findByText('Boreal entrou na fila.')).toBeVisible()
  expect(await screen.findByRole('cell', { name: 'Boreal' })).toBeVisible()
  expect(enviado).toEqual({
    navio: { nome: 'Boreal', comprimento_m: 229.5, capacidade: 80000 },
    carga: { tipo: 'GRANEL', volume: 70000, origem: '', destino: '' },
    calado_m: 12.5,
  })
})

test('cancelar pede confirmação e mostra a recusa da API', async () => {
  servidor.use(
    http.get(`${PORTO}/fila`, () => HttpResponse.json([escala('Aurora')])),
    http.patch(`${PORTO}/escalas/Aurora`, () =>
      HttpResponse.json({ detail: 'O navio não está mais na fila.' }, { status: 409 }),
    ),
  )
  const usuario = abrir('/portos/santos/navios')

  await usuario.click(await screen.findByRole('button', { name: 'Cancelar Aurora' }))
  await usuario.click(screen.getByRole('button', { name: 'Cancelar escala' }))

  expect(await screen.findByRole('alert')).toHaveTextContent('O navio não está mais na fila.')
})
