import { screen, within } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'
import type { Berco, Escala } from '@/api/cliente'
import { abrir } from '@/testes/abrir'
import { API, escala, painel, servidor, visitante } from '@/testes/servidor'

const PORTO = `${API}/portos/santos`
const CHEGADA: Escala['registros'][number] = {
  evento: 'CHEGADA',
  ocorrido_em: '2026-12-24T10:00:00Z',
  registrado_em: '2026-12-24T10:05:00Z',
  corrige: null,
  motivo: null,
}

function comNavios() {
  const [b1] = painel().bercos as [Berco]
  const atracado = escala('Boreal', {
    situacao: 'ATRACADA',
    proximos_eventos: ['INICIO_DA_OPERACAO', 'DESATRACACAO'],
  })
  const esperado = escala('Cometa', {
    situacao: 'ESPERADA',
    chegou_em: null,
    chegada_prevista: '2026-12-26T12:00:00Z',
    proximos_eventos: ['CHEGADA'],
  })
  const dados = painel({
    esperadas: [esperado],
    fila: [escala('Aurora', { registros: [CHEGADA] })],
    bercos: [{ ...b1, escala: atracado }],
  })
  servidor.use(http.get(`${PORTO}/painel`, () => HttpResponse.json(dados)))
}

test('separa os navios pela situação e só oferece os próximos eventos', async () => {
  comNavios()
  abrir('/portos/santos/movimentacao')

  const secao = async (nome: string) => within(await screen.findByRole('region', { name: nome }))
  const botoes = async (nome: string) =>
    (await secao(nome)).getAllByRole('button').map((botao) => botao.textContent)
  expect(await botoes('Atracados')).toEqual(['Iniciar operação', 'Registrar saída', 'Diário'])
  expect(await botoes('Fundeados')).toEqual(['Atracar', 'Diário'])
  expect(await botoes('Esperados')).toEqual(['Registrar chegada', 'Diário'])
})

test('mostra a recusa de um horário impossível', async () => {
  comNavios()
  const detail = 'O horário não pode estar no futuro.'
  servidor.use(
    http.post(`${PORTO}/escalas/Cometa/eventos`, () =>
      HttpResponse.json({ detail }, { status: 422 }),
    ),
  )
  const usuario = abrir('/portos/santos/movimentacao')

  await usuario.click(await screen.findByRole('button', { name: 'Registrar chegada: Cometa' }))
  await usuario.click(screen.getByRole('button', { name: 'Registrar chegada' }))

  expect(await screen.findByRole('alert')).toHaveTextContent(detail)
})

test('a correção exige um motivo', async () => {
  comNavios()
  let enviado: unknown
  servidor.use(
    http.patch(`${PORTO}/escalas/Aurora/eventos/CHEGADA`, async ({ request }) => {
      enviado = await request.json()
      return HttpResponse.json(escala('Aurora'))
    }),
  )
  const usuario = abrir('/portos/santos/movimentacao')

  await usuario.click(await screen.findByRole('button', { name: 'Diário: Aurora' }))
  await usuario.click(screen.getByRole('button', { name: 'Corrigir Chegada' }))
  const salvar = screen.getByRole('button', { name: 'Salvar correção' })
  expect(salvar).toBeDisabled()
  await usuario.type(screen.getByLabelText('Motivo'), 'Hora errada')
  await usuario.click(salvar)

  expect(await screen.findByText('Horário corrigido.')).toBeVisible()
  expect(enviado).toEqual({ ocorrido_em: '2026-12-24T10:00:00.000Z', motivo: 'Hora errada' })
})

test('quem só consulta vê o diário, mas não registra', async () => {
  comNavios()
  servidor.use(http.get(`${API}/sessao`, () => HttpResponse.json(visitante)))
  const usuario = abrir('/portos/santos/movimentacao')

  await usuario.click(await screen.findByRole('button', { name: 'Diário: Aurora' }))

  expect(screen.queryByRole('button', { name: /Corrigir|Registrar|Atracar/ })).toBeNull()
})
