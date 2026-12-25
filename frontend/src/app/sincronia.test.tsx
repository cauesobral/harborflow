import { act, screen, within } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { afterEach, expect, test, vi } from 'vitest'
import type { EscalaNaFila, Painel } from '@/api/cliente'
import { abrir } from '@/testes/abrir'
import {
  API,
  admin,
  escala,
  marina,
  painel,
  SEM_COBERTURA,
  santos,
  servidor,
} from '@/testes/servidor'

const PORTO = `${API}/portos/santos`

/** O banco falso: trocar `dados` é o mesmo que outra pessoa alterar o porto. */
function comPorto(inicial: Partial<Painel>) {
  const porto = { dados: painel(inicial) }
  servidor.use(http.get(`${PORTO}/painel`, () => HttpResponse.json(porto.dados)))
  return porto
}

const passarUmMinuto = () => act(() => vi.advanceTimersByTimeAsync(60_000))
const voltarAAba = () => act(async () => void window.dispatchEvent(new Event('visibilitychange')))

const chegada = {
  evento: 'CHEGADA' as const,
  ocorrido_em: '2026-12-24T10:00:00Z',
  registrado_em: '2026-12-24T10:01:00Z',
  usuario_id: 'u1',
  informado_pelo_porto: false,
  corrige: null,
  motivo: null,
}

afterEach(() => vi.useRealTimers())

test.each(['navios', 'movimentacao'])(
  '%s mostra sozinha o que outra pessoa mudou',
  async (tela) => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const porto = comPorto({ fila: [escala('Aurora')] })
    abrir(`/portos/santos/${tela}`)
    expect(await screen.findByRole('cell', { name: /^Aurora/ })).toBeVisible()

    porto.dados = painel({ fila: [escala('Boreal')] })
    await passarUmMinuto()

    expect(await screen.findByRole('cell', { name: /^Boreal/ })).toBeVisible()
    expect(screen.queryByRole('cell', { name: /^Aurora/ })).not.toBeInTheDocument()
  },
)

test('o plano e a política em uso também se atualizam sozinhos', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  let porto = santos
  let fila: EscalaNaFila[] = [escala('Aurora')]
  servidor.use(
    http.get(`${API}/portos`, () => HttpResponse.json([porto])),
    http.get(`${PORTO}/fila`, () => HttpResponse.json(fila)),
  )
  abrir('/portos/santos/politicas')
  const chegada = await screen.findByRole('region', { name: 'Ordem de chegada' })
  expect(await within(chegada).findByText('Aurora')).toBeVisible()

  porto = { ...santos, politica_padrao: 'ORDEM_DE_CHEGADA' }
  fila = [escala('Boreal')]
  await passarUmMinuto()

  expect(await within(chegada).findByText('Boreal')).toBeVisible()
  expect(within(chegada).getByText('Em uso neste porto')).toBeVisible()
})

test('voltar à aba atualiza os dados e o perfil de quem está conectado', async () => {
  let usuario = marina
  const porto = comPorto({ fila: [escala('Aurora')] })
  servidor.use(http.get(`${API}/sessao`, () => HttpResponse.json(usuario)))
  abrir('/portos/santos/navios')
  expect(await screen.findByRole('cell', { name: /^Aurora/ })).toBeVisible()

  usuario = { ...marina, perfil: 'CONSULTA' }
  porto.dados = painel({ fila: [escala('Boreal')] })
  await voltarAAba()

  expect(await screen.findByRole('cell', { name: /^Boreal/ })).toBeVisible()
  expect(await screen.findByText(/Sua conta é só para consulta/)).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Incluir navio' })).not.toBeInTheDocument()
})

test('uma tela já visitada não reaparece com os dados de antes da operação', async () => {
  const porto = comPorto({ fila: [escala('Aurora')] })
  const navioNoHistorico = { atual: escala('Aurora') }
  let segurar = false
  servidor.use(
    http.get(`${PORTO}/historico/opcoes`, () =>
      HttpResponse.json({ navios: [], bercos: [], cobertura: SEM_COBERTURA }),
    ),
    http.get(`${PORTO}/historico`, () =>
      // Uma rede que não responde: na tela só pode ficar o que estava guardado
      segurar
        ? new Promise<never>(() => {})
        : HttpResponse.json({ total: 1, escalas: [navioNoHistorico.atual] }),
    ),
    http.patch(`${PORTO}/escalas/Aurora`, () => {
      porto.dados = painel({ fila: [], sugestao: null })
      segurar = true
      return HttpResponse.json(escala('Aurora', { situacao: 'CANCELADA' }))
    }),
  )
  const usuario = abrir('/portos/santos/historico')
  expect(await screen.findByRole('cell', { name: 'Na fila' })).toBeVisible()

  await usuario.click(screen.getByRole('link', { name: 'Navios' }))
  await usuario.click(await screen.findByRole('button', { name: 'Cancelar Aurora' }))
  await usuario.click(screen.getByRole('button', { name: 'Cancelar escala' }))
  expect(await screen.findByText('Escala do Aurora cancelada.')).toBeVisible()
  await usuario.click(screen.getByRole('link', { name: 'Histórico' }))

  expect(await screen.findByText('Carregando…')).toBeVisible()
  expect(screen.queryByRole('cell', { name: 'Na fila' })).not.toBeInTheDocument()
})

test('o diário aberto acompanha os registros novos', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  const porto = comPorto({ fila: [escala('Aurora', { registros: [chegada] })] })
  const usuario = abrir('/portos/santos/movimentacao')
  await usuario.click(await screen.findByRole('button', { name: 'Diário: Aurora' }))
  const diario = within(screen.getByRole('dialog'))
  expect(diario.getAllByRole('listitem')).toHaveLength(1)

  const perda = {
    ...chegada,
    evento: 'PERDA_DA_VEZ' as const,
    motivo: 'Recusou o berço',
    registrado_em: '2026-12-24T11:00:00Z',
  }
  porto.dados = painel({ fila: [escala('Aurora', { registros: [chegada, perda] })] })
  await passarUmMinuto()

  expect(await diario.findByText(/Recusou o berço/)).toBeVisible()
})

test('editar um navio envia só o que foi alterado', async () => {
  let enviado: unknown
  comPorto({
    fila: [],
    esperadas: [
      escala('Boreal', {
        situacao: 'ESPERADA',
        chegou_em: null,
        chegada_prevista: '2026-12-26T12:00:00Z',
        anuencias: ['ANVISA'],
      }),
    ],
  })
  servidor.use(
    http.patch(`${PORTO}/escalas/Boreal`, async ({ request }) => {
      enviado = await request.json()
      return HttpResponse.json(escala('Boreal'))
    }),
  )
  const usuario = abrir('/portos/santos/navios')
  await usuario.click(await screen.findByRole('button', { name: 'Editar Boreal' }))
  await usuario.clear(screen.getByLabelText('Calado (m)'))
  await usuario.type(screen.getByLabelText('Calado (m)'), '11')
  await usuario.click(screen.getByLabelText('Marinha'))
  await usuario.click(screen.getByRole('button', { name: 'Salvar' }))

  expect(await screen.findByText('Boreal atualizado.')).toBeVisible()
  expect(enviado).toEqual({ calado_m: 11, anuencias: ['ANVISA', 'MARINHA'] })
})

test('editar um berço envia só o que foi alterado', async () => {
  let enviado: unknown
  servidor.use(
    http.get(`${API}/sessao`, () => HttpResponse.json(admin)),
    http.patch(`${PORTO}/bercos/b1`, async ({ request }) => {
      enviado = await request.json()
      return HttpResponse.json({})
    }),
  )
  const usuario = abrir('/portos/santos/bercos')
  await usuario.click(await screen.findByRole('button', { name: 'Editar B1' }))
  await usuario.click(screen.getByLabelText('Em manutenção'))
  await usuario.click(screen.getByRole('button', { name: 'Salvar' }))

  expect(await screen.findByText('B1 atualizado.')).toBeVisible()
  expect(enviado).toEqual({ em_manutencao: true })
})

test('os limites acompanham outra pessoa sem perder o que está sendo digitado', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  let porto = santos
  servidor.use(
    http.get(`${API}/sessao`, () => HttpResponse.json(admin)),
    http.get(`${API}/portos`, () => HttpResponse.json([porto])),
  )
  const usuario = abrir('/portos/santos/administracao/limites')
  const vento = await screen.findByLabelText('Vento crítico (m/s)')
  await usuario.clear(vento)
  await usuario.type(vento, '10')

  porto = {
    ...santos,
    limites: { vento_critico_ms: 12, chuva_critica_mm: 2, mare_minima_m: 1 },
  }
  await passarUmMinuto()

  expect(await screen.findByDisplayValue('2')).toBe(
    screen.getByLabelText('Chuva que para a operação (mm por hora)'),
  )
  expect(vento).toHaveValue(10)
})

test('a hora em que o navio atracou é a mesma da tela Histórico, mesmo se mudou de berço', async () => {
  const atracacao = (berco: string, inicio: string, fim: string | null) => ({
    berco_id: berco,
    berco_identificador: berco.toUpperCase(),
    inicio,
    fim,
    operacao_inicio: null,
    operacao_fim: null,
    operador_id: 'u1',
    politica: null,
    paradas: [],
    praticos: null,
    rebocadores: null,
  })
  const aurora = escala('Aurora', {
    situacao: 'ATRACADA',
    atracacoes_anteriores: [atracacao('b1', '2026-12-20T12:00:00Z', '2026-12-22T12:00:00Z')],
    atracacao: atracacao('b2', '2026-12-22T12:00:00Z', null),
  })
  const [b1, b2] = painel().bercos
  if (!b1 || !b2) throw new Error('O painel falso tem dois berços')
  comPorto({ fila: [], bercos: [b1, { ...b2, escala: aurora }] })
  abrir('/portos/santos/movimentacao')

  const linha = await screen.findByRole('row', { name: /Aurora/ })
  expect(linha).toHaveTextContent('20/12/2026')
  expect(linha).not.toHaveTextContent('22/12/2026')
})
