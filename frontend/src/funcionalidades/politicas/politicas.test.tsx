import { screen } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'
import { abrir } from '@/testes/abrir'
import { API, admin, escala, santos, servidor } from '@/testes/servidor'

const PORTO = `${API}/portos/santos`

test('o administrador troca a política do porto', async () => {
  let porto = santos
  servidor.use(
    http.get(`${API}/sessao`, () => HttpResponse.json(admin)),
    http.get(`${API}/portos`, () => HttpResponse.json([porto])),
    http.get(`${PORTO}/fila`, () => HttpResponse.json([escala('Aurora')])),
    http.patch(`${PORTO}/configuracao`, async ({ request }) => {
      porto = { ...porto, ...((await request.json()) as object) }
      return HttpResponse.json(porto)
    }),
  )
  const usuario = abrir('/portos/santos/politicas')

  await usuario.click(
    await screen.findByRole('button', { name: 'Usar esta política: Ordem de chegada' }),
  )

  expect(
    await screen.findByRole('button', { name: 'Usar esta política: Tipo de atracação' }),
  ).toBeVisible()
  expect(
    screen.queryByRole('button', { name: 'Usar esta política: Ordem de chegada' }),
  ).not.toBeInTheDocument()
})

test('o operador só compara', async () => {
  servidor.use(http.get(`${PORTO}/fila`, () => HttpResponse.json([escala('Aurora')])))
  abrir('/portos/santos/politicas')

  expect(await screen.findByText('Em uso neste porto')).toBeVisible()
  expect(screen.queryByRole('button', { name: /^Usar/ })).not.toBeInTheDocument()
})
