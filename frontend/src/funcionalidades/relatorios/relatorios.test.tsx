import { screen, within } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { beforeEach, expect, test } from 'vitest'
import type { Relatorio } from '@/api/cliente'
import { abrir } from '@/testes/abrir'
import { API, SEM_COBERTURA, servidor, visitante } from '@/testes/servidor'

const HISTORICO = `${API}/portos/santos/historico`

const pronto: Relatorio = {
  id: 'r1',
  porto_nome: 'Porto de Santos',
  de: '2026-01-01',
  ate: '2026-12-31',
  situacao: 'PRONTO',
  pedido_em: new Date().toISOString(),
  navios: 1234,
  visto: false,
}

let relatorios: Relatorio[]
let processamentos: number

beforeEach(() => {
  relatorios = []
  processamentos = 0
  servidor.use(
    http.get(HISTORICO, () => HttpResponse.json({ total: 0, escalas: [] })),
    http.get(`${HISTORICO}/opcoes`, () =>
      HttpResponse.json({ navios: [], bercos: [], cobertura: SEM_COBERTURA }),
    ),
    http.get(`${API}/relatorios`, () => HttpResponse.json({ disponivel: true, relatorios })),
    http.post(`${API}/portos/santos/relatorios`, async ({ request }) => {
      const periodo = (await request.json()) as Pick<Relatorio, 'de' | 'ate'>
      relatorios = [{ ...pronto, ...periodo, situacao: 'NA_FILA', navios: null }]
      return HttpResponse.json(relatorios[0], { status: 202 })
    }),
    http.post(`${API}/relatorios/processar`, () => {
      processamentos += 1
      relatorios = relatorios.map((r) => ({ ...r, situacao: 'PRONTO', navios: 1234 }))
      return new HttpResponse(null, { status: 204 })
    }),
    http.post(`${API}/relatorios/vistos`, async ({ request }) => {
      const { ids } = (await request.json()) as { ids: string[] }
      relatorios = relatorios.map((r) => ({ ...r, visto: r.visto || ids.includes(r.id) }))
      return new HttpResponse(null, { status: 204 })
    }),
  )
})

test('do pedido ao download pelo sino', async () => {
  const usuario = abrir('/portos/santos/historico?de=2026-01-01&ate=2026-06-30')

  await usuario.click(await screen.findByRole('button', { name: 'Gerar relatório' }))
  const janela = screen.getByRole('dialog')
  expect(within(janela).getByLabelText('Primeiro dia')).toHaveValue('2026-01-01')
  await usuario.click(within(janela).getByRole('button', { name: 'Gerar' }))

  expect(await screen.findByText(/O sino avisa quando ficar pronto/)).toBeVisible()
  await usuario.click(await screen.findByRole('button', { name: 'Notificações, 1 nova' }))
  const link = screen.getByRole('link', {
    name: /^Baixar planilha \(1\.234 navios\).*Porto de Santos, 01\/01\/2026 a 30\/06\/2026$/,
  })
  expect(link).toHaveAttribute('href', '/api/v1/relatorios/r1/arquivo')
  expect(processamentos).toBe(1)
  expect(await screen.findByRole('button', { name: 'Notificações' })).toBeVisible()
})

test('um pedido que ficou pelo caminho volta a ser processado ao abrir o site', async () => {
  relatorios = [{ ...pronto, situacao: 'PROCESSANDO' }]
  abrir('/portos/santos/historico')
  expect(await screen.findByRole('button', { name: 'Notificações, 1 nova' })).toBeVisible()
})

test('mostra o motivo da falha e o que está na fila', async () => {
  const perdido = new Date(Date.now() - 2 * 60 * 60 * 1000).toISOString()
  relatorios = [
    { ...pronto, situacao: 'FALHOU', motivo_da_falha: 'Peça um período menor.' },
    { ...pronto, id: 'r2', situacao: 'NA_FILA', pedido_em: perdido },
  ]
  const usuario = abrir('/portos/santos/historico')

  await usuario.click(await screen.findByRole('button', { name: 'Notificações, 1 nova' }))
  expect(screen.getByText('Peça um período menor.')).toBeVisible()
  expect(screen.getByText('Na fila…')).toBeVisible()
  await usuario.keyboard('{Escape}')
  expect(screen.queryByRole('region', { name: 'Notificações' })).not.toBeInTheDocument()
  expect(processamentos).toBe(0)
})

test('não deixa pedir um período invertido', async () => {
  const usuario = abrir('/portos/santos/historico?de=2026-02-01&ate=2026-01-01')
  await usuario.click(await screen.findByRole('button', { name: 'Gerar relatório' }))
  expect(screen.getByText('Vem antes do primeiro dia.')).toBeVisible()
  expect(screen.getByRole('button', { name: 'Gerar' })).toBeDisabled()
})

test('o visitante também pede relatórios', async () => {
  servidor.use(http.get(`${API}/sessao`, () => HttpResponse.json(visitante)))
  relatorios = [pronto]
  const usuario = abrir('/portos/santos/historico')
  expect(await screen.findByRole('button', { name: 'Gerar relatório' })).toBeVisible()
  await usuario.click(await screen.findByRole('button', { name: 'Notificações, 1 nova' }))
  expect(screen.getByText('Só você os vê, até sair da demonstração.')).toBeVisible()
})

test('quem só consulta não tem relatórios', async () => {
  servidor.use(
    http.get(`${API}/sessao`, () => HttpResponse.json({ ...visitante, perfil: 'CONSULTA' })),
  )
  const usuario = abrir('/portos/santos/historico')
  await screen.findByText(/Nenhum navio chegou ainda/)
  expect(screen.queryByRole('button', { name: /relatório/ })).not.toBeInTheDocument()
  await usuario.click(screen.getByRole('button', { name: 'Notificações' }))
  expect(screen.getByRole('heading', { name: 'Alertas do Porto de Santos' })).toBeVisible()
  expect(screen.queryByRole('heading', { name: 'Relatórios' })).not.toBeInTheDocument()
})
