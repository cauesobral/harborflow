import { screen, waitFor, within } from '@testing-library/react'
import type { UserEvent } from '@testing-library/user-event'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'
import type { Berco, Escala, Painel } from '@/api/cliente'
import { abrir } from '@/testes/abrir'
import { API, escala, painel, servidor, visitante } from '@/testes/servidor'

const PORTO = `${API}/portos/santos`
const CHEGADA: Escala['registros'][number] = {
  evento: 'CHEGADA',
  ocorrido_em: '2026-12-24T10:00:00Z',
  registrado_em: '2026-12-24T10:05:00Z',
  informado_pelo_porto: false,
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

const verAba = async (usuario: UserEvent, nome: string) =>
  usuario.click(await screen.findByRole('button', { name: new RegExp(`^${nome} \\(`) }))

const OPERANDO: Escala['atracacao'] = {
  berco_id: 'b1',
  berco_identificador: 'B1',
  inicio: '2026-12-24T10:00:00Z',
  operacao_inicio: '2026-12-24T11:00:00Z',
  fim: null,
  operador_id: 'u1',
  politica: null,
  paradas: [],
}

function comAtracado(campos: Partial<Escala>, clima: Partial<Painel['clima']> = {}) {
  const base = painel()
  const [b1, b2] = base.bercos as [Berco, Berco]
  const boreal = escala('Boreal', { situacao: 'ATRACADA', atracacao: OPERANDO, ...campos })
  const { exige_motivo_em: _, ...atracada } = { ...boreal, bercos_livres: ['b2'] }
  const dados = {
    ...base,
    clima: base.clima && { ...base.clima, ...clima },
    fila: [],
    bercos: [{ ...b1, escala: atracada }, b2],
  }
  servidor.use(http.get(`${PORTO}/painel`, () => HttpResponse.json(dados)))
}

test('com chuva, avisa e sugere o motivo da parada', async () => {
  comAtracado(
    { proximos_eventos: ['FIM_DA_OPERACAO', 'PARADA'] },
    { cargas_paradas: ['GRANEL_SOLIDO'] },
  )
  let enviado: unknown
  servidor.use(
    http.post(`${PORTO}/escalas/Boreal/eventos`, async ({ request }) => {
      enviado = await request.json()
      return HttpResponse.json(escala('Boreal'))
    }),
  )
  const usuario = abrir('/portos/santos/movimentacao')

  expect(await screen.findByText('Chove: pare a operação')).toBeVisible()
  await usuario.click(screen.getByRole('button', { name: 'Parar operação: Boreal' }))
  expect(screen.getByLabelText('Motivo da parada')).toHaveValue('CHUVA')
  await usuario.click(screen.getByRole('button', { name: 'Parar operação' }))

  await waitFor(() =>
    expect(enviado).toMatchObject({ evento: 'PARADA', motivo_da_parada: 'CHUVA' }),
  )
})

test('mostra a parada em curso e a produtividade abaixo da mínima', async () => {
  const parada = { motivo: 'EQUIPAMENTO' as const, inicio: '2026-12-24T12:00:00Z', fim: null }
  comAtracado({
    atracacao: { ...OPERANDO, paradas: [parada] },
    produtividade: {
      minima_por_dia: 12000,
      realizada_por_dia: null,
      prazo: '2026-12-24T14:00:00Z',
      abaixo_da_minima: true,
    },
    proximos_eventos: ['RETOMADA'],
  })
  abrir('/portos/santos/movimentacao')

  expect(await screen.findByText(/Parada desde .*: equipamento do terminal/)).toBeVisible()
  expect(screen.getByText('Abaixo da produtividade mínima')).toBeVisible()
  expect(screen.queryByText(/Terminar até/)).not.toBeInTheDocument()
})

test('mudar de berço exige um motivo', async () => {
  comAtracado({ proximos_eventos: ['MUDANCA_DE_BERCO'] })
  let enviado: unknown
  servidor.use(
    http.post(`${PORTO}/escalas/Boreal/mudanca-de-berco`, async ({ request }) => {
      enviado = await request.json()
      return HttpResponse.json(escala('Boreal'))
    }),
  )
  const usuario = abrir('/portos/santos/movimentacao')

  await usuario.click(await screen.findByRole('button', { name: 'Mudar de berço: Boreal' }))
  const acao = screen.getByRole('button', { name: 'Mudar de berço' })
  expect(acao).toBeDisabled()
  await usuario.type(screen.getByLabelText('Motivo da mudança'), 'Troca de terminal')
  await usuario.click(acao)

  expect(await screen.findByText('Boreal mudou para o B2.')).toBeVisible()
  expect(enviado).toMatchObject({ berco_id: 'b2', motivo: 'Troca de terminal', praticos: 1 })
})

test('perder a vez exige um motivo', async () => {
  servidor.use(
    http.get(`${PORTO}/painel`, () =>
      HttpResponse.json(
        painel({ fila: [escala('Aurora', { proximos_eventos: ['ATRACACAO', 'PERDA_DA_VEZ'] })] }),
      ),
    ),
  )
  const usuario = abrir('/portos/santos/movimentacao')

  await usuario.click(await screen.findByRole('button', { name: 'Perdeu a vez: Aurora' }))
  const acao = screen.getByRole('button', { name: 'Perdeu a vez' })
  expect(acao).toBeDisabled()
  await usuario.type(screen.getByLabelText('Motivo'), 'Recusou o berço')
  expect(acao).toBeEnabled()
})

test('separa os navios pela situação e só oferece os próximos eventos', async () => {
  comNavios()
  const usuario = abrir('/portos/santos/movimentacao')

  const botoes = async (nome: string) => {
    await verAba(usuario, nome)
    const secao = within(screen.getByRole('region', { name: nome }))
    // Os botões que abrem os detalhes no celular só têm um ícone
    return secao.getAllByRole('button').flatMap((botao) => botao.textContent || [])
  }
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

  await verAba(usuario, 'Esperados')
  await usuario.click(screen.getByRole('button', { name: 'Registrar chegada: Cometa' }))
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

  await verAba(usuario, 'Fundeados')
  await usuario.click(screen.getByRole('button', { name: 'Diário: Aurora' }))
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

  await verAba(usuario, 'Fundeados')
  await usuario.click(screen.getByRole('button', { name: 'Diário: Aurora' }))

  expect(screen.queryByRole('button', { name: /Corrigir|Registrar|Atracar/ })).toBeNull()
})

test('o que veio do porto aparece como informado por ele', async () => {
  const dados = painel()
  const registro = {
    evento: 'CHEGADA' as const,
    ocorrido_em: '2026-12-23T12:00:00Z',
    registrado_em: '2026-12-24T12:00:00Z',
    corrige: null,
    motivo: null,
    informado_pelo_porto: true,
  }
  const atracado = escala('Boreal', {
    situacao: 'ATRACADA',
    registros: [registro],
    proximos_eventos: [],
    atracacao: {
      berco_id: 'b1',
      berco_identificador: 'B1',
      inicio: null,
      fim: null,
      politica: null,
      operador_id: null,
    } as unknown as Escala['atracacao'],
  })
  servidor.use(
    http.get(`${PORTO}/painel`, () =>
      HttpResponse.json({
        ...dados,
        fila: [escala('Aurora', { chegou_em: null })],
        sugestao: null,
        bercos: [{ ...(dados.bercos[0] as Berco), escala: atracado }],
      }),
    ),
  )
  const usuario = abrir('/portos/santos/movimentacao')

  expect(await screen.findByRole('cell', { name: /Não informada/ })).toBeVisible()
  expect(screen.getByRole('cell', { name: /Não informado/ })).toBeVisible()
  await verAba(usuario, 'Fundeados')
  expect(screen.getByRole('cell', { name: /Não informado/ })).toBeVisible()
  await verAba(usuario, 'Atracados')
  await usuario.click(screen.getByRole('button', { name: /Diário.*Boreal/ }))
  expect(await screen.findByText(/Informado pelo porto, lido em/)).toBeVisible()
})

test('procura o navio em todas as situações e mostra poucos por página', async () => {
  const fila = Array.from({ length: 25 }, (_, i) => escala(`Navio ${i + 1}`))
  const esperado = escala('São Luís', { situacao: 'ESPERADA', chegou_em: null })
  servidor.use(
    http.get(`${PORTO}/painel`, () =>
      HttpResponse.json(painel({ fila, esperadas: [esperado], sugestao: null })),
    ),
  )
  const usuario = abrir('/portos/santos/movimentacao')

  expect(await screen.findByText('1 a 20 de 25')).toBeVisible()
  expect(screen.queryByRole('cell', { name: 'Navio 21' })).toBeNull()
  await usuario.click(screen.getByRole('button', { name: 'Próxima' }))
  expect(screen.getByRole('cell', { name: 'Navio 21' })).toBeVisible()
  expect(screen.getByRole('button', { name: 'Próxima' })).toBeDisabled()

  const busca = screen.getByRole('searchbox', { name: 'Buscar navio' })
  await usuario.type(busca, 'sao l')
  expect(screen.getByRole('button', { name: 'Fundeados (0)' })).toBeVisible()
  expect(screen.getByRole('cell', { name: 'São Luís' })).toBeVisible()
  await usuario.type(busca, 'x')
  expect(screen.getByText('Nenhum navio com esse nome.')).toBeVisible()
})

test.each([
  [{ anuencias_pendentes: ['ANVISA', 'MARINHA'] as const }, 'Falta liberar: Anvisa e Marinha'],
  [{ a_completar: true }, 'Faltam a capacidade, o comprimento ou o calado do navio.'],
])('avisa ao abrir a atracação de um navio que não pode atracar', async (campos, aviso) => {
  const navio = escala('Aurora', campos as Partial<Painel['fila'][number]>)
  servidor.use(http.get(`${PORTO}/painel`, () => HttpResponse.json(painel({ fila: [navio] }))))
  const usuario = abrir('/portos/santos/movimentacao')

  await usuario.click(await screen.findByRole('button', { name: 'Atracar: Aurora' }))
  const janela = within(screen.getByRole('dialog'))

  expect(janela.getByText(aviso)).toBeVisible()
  expect(janela.getByRole('link', { name: 'Completar em Navios' })).toHaveAttribute(
    'href',
    '/portos/santos/navios',
  )
  expect(janela.getByRole('button', { name: 'Atracar' })).toBeDisabled()
})
