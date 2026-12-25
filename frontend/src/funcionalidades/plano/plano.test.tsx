import { screen, within } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'
import type { Plano } from '@/api/cliente'
import { abrir } from '@/testes/abrir'
import { API, servidor } from '@/testes/servidor'

const ocupacao = (navio: string, inicio: string, fim: string, atracado = false) => ({
  escala_id: navio,
  navio,
  inicio: `2026-12-${inicio}:00Z`,
  fim: `2026-12-${fim}:00Z`,
  atracado,
})

function comPlano(campos: Partial<Plano>) {
  const plano: Plano = {
    calculado_em: '2026-12-24T12:00:00Z',
    bercos: [],
    sem_berco: [],
    ...campos,
  }
  servidor.use(http.get(`${API}/portos/santos/plano`, () => HttpResponse.json(plano)))
}

test('lista as atracações previstas na ordem de entrada', async () => {
  comPlano({
    bercos: [
      {
        id: 'b1',
        identificador: 'B1',
        em_manutencao: false,
        ocupacoes: [
          ocupacao('Aurora', '23T10:00', '25T10:00', true),
          ocupacao('Cometa', '25T12:00', '26T10:00'),
        ],
      },
      {
        id: 'b2',
        identificador: 'B2',
        em_manutencao: false,
        ocupacoes: [ocupacao('Boreal', '24T12:00', '24T20:00')],
      },
    ],
    sem_berco: [
      { escala_id: 'g', navio: 'Gigante', motivo: 'COMPRIMENTO' },
      { escala_id: 'q', navio: 'Químico', motivo: 'CARGA' },
      { escala_id: 'l', navio: 'Longo', motivo: 'COMPRIMENTO' },
    ],
  })
  abrir('/portos/santos/plano')

  const [, ...linhas] = await screen.findAllByRole('row')
  expect(linhas.map((linha) => within(linha).getAllByRole('cell')[0]?.textContent)).toEqual([
    'Aurora',
    'Boreal',
    'Cometa',
  ])
  expect(linhas[0]).toHaveTextContent('Atracado')
  expect(screen.getByRole('heading', { name: 'Sem berço previsto (3)' })).toBeVisible()
  const [comprimento, carga] = screen.getAllByRole('definition')
  expect(comprimento).toHaveTextContent('Gigante e Longo')
  expect(comprimento?.previousElementSibling).toHaveTextContent(/^Comprimento acima do limite/)
  expect(carga).toHaveTextContent('Químico')
})

test('sem navios, explica que não há o que planejar', async () => {
  comPlano({})
  abrir('/portos/santos/plano')

  expect(await screen.findByText(/Nenhum navio atracado, na fila ou esperado/)).toBeVisible()
})
