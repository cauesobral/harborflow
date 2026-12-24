import { screen, waitFor, within } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'
import type { Painel } from '@/api/cliente'
import { abrir } from '@/testes/abrir'
import { API, escala, painel, servidor } from '@/testes/servidor'

const PORTO = `${API}/portos/santos`
const comPainel = (campos: Partial<Painel>) =>
  servidor.use(http.get(`${PORTO}/painel`, () => HttpResponse.json(painel(campos))))

test('atraca o navio sugerido e recarrega o painel', async () => {
  const enviados: unknown[] = []
  servidor.use(
    http.post(`${PORTO}/atracacoes`, async ({ request }) => {
      enviados.push(await request.json())
      comPainel({ fila: [], sugestao: null })
      const atracacao = { berco_identificador: 'B1' }
      return HttpResponse.json({ ...escala('Aurora'), atracacao }, { status: 201 })
    }),
  )
  const usuario = abrir('/portos/santos/painel')

  const [sugerido] = await screen.findAllByRole('button', { name: 'Atracar Aurora' })
  await usuario.click(sugerido as HTMLElement)

  expect(await screen.findByText('Aurora atracou no B1.')).toBeVisible()
  expect(await screen.findByText('Nenhuma atracação possível agora')).toBeVisible()
  expect(enviados).toEqual([{ escala_id: 'Aurora', berco_id: 'b1', politica: 'ORDEM_DE_CHEGADA' }])
})

test('na escolha manual, oferece só os berços que a API informou e mostra a recusa', async () => {
  comPainel({ fila: [escala('Aurora', { bercos_livres: ['b2'] })], sugestao: null })
  servidor.use(
    http.post(`${PORTO}/atracacoes`, () =>
      HttpResponse.json({ detail: 'O berço já está ocupado.' }, { status: 409 }),
    ),
  )
  const usuario = abrir('/portos/santos/painel')

  await usuario.click(await screen.findByRole('button', { name: 'Atracar Aurora' }))
  const janela = within(screen.getByRole('dialog'))
  expect(janela.getAllByRole('option').map((o) => o.textContent)).toEqual(['B2, até 300 m'])
  await usuario.click(janela.getByRole('button', { name: 'Atracar' }))

  expect(await janela.findByRole('alert')).toHaveTextContent('O berço já está ocupado.')
})

test('explica por que cada navio não pode atracar', async () => {
  comPainel({
    fila: [
      escala('Fundo', { bloqueios: ['MARE'] }),
      escala('Longo', { cabe_no_porto: false, bercos_livres: [] }),
      escala('Paciente', { bercos_livres: [] }),
    ],
  })
  abrir('/portos/santos/painel')

  const linha = async (nome: string) =>
    (await screen.findByRole('heading', { name: nome })).closest('li')
  expect(await linha('Fundo')).toHaveTextContent('Calado alto demais')
  expect(await linha('Longo')).toHaveTextContent('Sem berço compatível')
  expect(await linha('Paciente')).toHaveTextContent('Espera um berço')
})

test('sem previsão, informa que não avaliou o risco', async () => {
  comPainel({ clima: null, mare: null, fila: [escala('Aurora', { risco: 'NAO_AVALIADO' })] })
  abrir('/portos/santos/painel')

  expect(await screen.findAllByText('Não avaliado')).toHaveLength(4)
  expect(screen.getByText('Risco não avaliado')).toBeVisible()
  expect(screen.getByText(/Sem previsão de maré: confira/)).toBeVisible()
})

test('avançar o turno pede confirmação', async () => {
  let turnos = 0
  comPainel({ bercos: painel().bercos.map((berco) => ({ ...berco, escala: escala('Boreal') })) })
  servidor.use(
    http.post(`${PORTO}/turnos`, () => {
      turnos += 1
      return HttpResponse.json({ bercos_liberados: 1 })
    }),
  )
  const usuario = abrir('/portos/santos/painel')

  await usuario.click(await screen.findByRole('button', { name: 'Avançar turno' }))
  expect(turnos).toBe(0)
  const janela = within(screen.getByRole('dialog'))
  await usuario.click(janela.getByRole('button', { name: 'Avançar turno' }))

  expect(await screen.findByText('1 berço liberado.')).toBeVisible()
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
})
