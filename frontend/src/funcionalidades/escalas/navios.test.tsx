import { screen, within } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'
import { abrir } from '@/testes/abrir'
import { API, escala, painel, servidor } from '@/testes/servidor'

const PORTO = `${API}/portos/santos`

test('valida e inclui um navio na fila', async () => {
  const fila = [escala('Aurora')]
  let enviado: unknown
  servidor.use(
    http.get(`${PORTO}/painel`, () => HttpResponse.json(painel({ fila }))),
    http.post(`${PORTO}/escalas`, async ({ request }) => {
      enviado = await request.json()
      fila.push(escala('Boreal'))
      return HttpResponse.json(escala('Boreal'), { status: 201 })
    }),
  )
  const usuario = abrir('/portos/santos/navios')

  await usuario.click(await screen.findByRole('button', { name: 'Incluir navio' }))
  const janela = within(screen.getByRole('dialog'))
  const enviar = janela.getByRole('button', { name: 'Incluir navio' })
  await usuario.type(janela.getByLabelText('Calado (m)'), '-1')
  await usuario.click(enviar)
  expect(await janela.findByText('Use um valor maior que zero.')).toBeVisible()
  expect(enviado).toBeUndefined()

  await usuario.type(janela.getByLabelText('Nome do navio'), 'Boreal')
  await usuario.type(janela.getByLabelText('Comprimento (m)'), '229.5')
  await usuario.clear(janela.getByLabelText('Calado (m)'))
  await usuario.type(janela.getByLabelText('Calado (m)'), '12.5')
  await usuario.selectOptions(janela.getByLabelText('Carga'), 'GRANEL_SOLIDO')
  await usuario.type(janela.getByLabelText('Volume (toneladas)'), '70000')
  await usuario.type(janela.getByLabelText('Capacidade (toneladas)'), '80000')
  await usuario.type(janela.getByLabelText('Número IMO'), '9074729')
  await usuario.clear(janela.getByLabelText('Chegada'))
  await usuario.type(janela.getByLabelText('Chegada'), '2026-12-24T08:15')
  await usuario.selectOptions(janela.getByLabelText('Tipo de atracação'), 'PRIORITARIA')
  await usuario.click(janela.getByLabelText('Anvisa'))
  await usuario.click(enviar)

  expect(await screen.findByText('Boreal entrou na fila.')).toBeVisible()
  expect(await screen.findByRole('cell', { name: /^Boreal/ })).toBeVisible()
  expect(enviado).toEqual({
    navio: {
      nome: 'Boreal',
      comprimento_m: 229.5,
      capacidade: 80000,
      imo: '9074729',
      boca_m: null,
      arqueacao_bruta: null,
    },
    carga: { tipo: 'GRANEL_SOLIDO', volume: 70000, origem: '', destino: '' },
    calado_m: 12.5,
    tipo_de_atracacao: 'PRIORITARIA',
    anuencias: ['ANVISA'],
    chegou_em: new Date('2026-12-24T08:15').toISOString(),
  })
})

test('cancelar pede confirmação e mostra a recusa da API', async () => {
  servidor.use(
    http.get(`${PORTO}/painel`, () => HttpResponse.json(painel())),
    http.patch(`${PORTO}/escalas/Aurora`, () =>
      HttpResponse.json({ detail: 'O navio não está mais na fila.' }, { status: 409 }),
    ),
  )
  const usuario = abrir('/portos/santos/navios')

  await usuario.click(await screen.findByRole('button', { name: 'Cancelar Aurora' }))
  await usuario.click(screen.getByRole('button', { name: 'Cancelar escala' }))

  expect(await screen.findByRole('alert')).toHaveTextContent('O navio não está mais na fila.')
})

test('um navio anunciado fica entre os esperados', async () => {
  const anunciado = escala('Boreal', {
    situacao: 'ESPERADA',
    chegou_em: null,
    chegada_prevista: '2026-12-26T12:00:00Z',
  })
  servidor.use(
    http.get(`${PORTO}/painel`, () =>
      HttpResponse.json(painel({ fila: [], esperadas: [anunciado] })),
    ),
  )
  const usuario = abrir('/portos/santos/navios')

  expect(await screen.findByRole('cell', { name: /Prevista para/ })).toBeVisible()
  await usuario.click(screen.getByRole('button', { name: 'Editar Boreal' }))
  expect(screen.getByLabelText('Previsão de chegada')).toBeVisible()
})

test('mostra o que veio do porto, o que falta e o que ele informa de diferente', async () => {
  const anunciado = escala('Boreal', {
    situacao: 'ESPERADA',
    chegou_em: null,
    chegada_prevista: '2026-12-26T12:00:00Z',
    a_completar: true,
    navio: { ...escala('Boreal').navio, capacidade: null },
    anuncio: {
      mercadorias: 'Milho a granel',
      berco: 'Terminal XXXIX',
      diferencas: { chegada_prevista: null, calado_m: 12.5, carga: null },
    },
  })
  let importou = false
  servidor.use(
    http.get(`${PORTO}/painel`, () =>
      HttpResponse.json(painel({ fila: [], esperadas: importou ? [anunciado] : [] })),
    ),
    http.post(`${PORTO}/importacao`, () => {
      importou = true
      return HttpResponse.json({
        disponivel: true,
        atualizada_em: '2026-12-24T12:00:00Z',
        importou: true,
        falhou: false,
      })
    }),
  )
  abrir('/portos/santos/navios')

  expect(await screen.findByRole('cell', { name: 'Capacidade' })).toBeVisible()
  expect(screen.getByRole('cell', { name: /Milho a granel/ })).toBeVisible()
  expect(screen.getByRole('cell', { name: 'Terminal XXXIX' })).toBeVisible()
  expect(screen.getByText('O porto informa 12,5 m')).toBeVisible()
  expect(
    screen.getByText(/^Navios esperados, fundeados e atracados publicados pelo Porto de Santos/),
  ).toBeVisible()
})

test('com a lista do porto fora do ar, avisa de quando são os dados', async () => {
  servidor.use(
    http.post(`${PORTO}/importacao`, () =>
      HttpResponse.json({
        disponivel: true,
        atualizada_em: '2026-12-24T12:00:00Z',
        importou: false,
        falhou: true,
      }),
    ),
  )
  abrir('/portos/santos/navios')

  expect(await screen.findByText(/^As listas do porto estão fora do ar/)).toBeVisible()
})

test('marca a quantidade de contêineres que o sistema estimou', async () => {
  const navio = escala('Boreal', {
    carga: { tipo: 'CONTEINERES', volume: 700, origem: '', destino: '' },
    volume_estimado: true,
  })
  servidor.use(http.get(`${PORTO}/painel`, () => HttpResponse.json(painel({ fila: [navio] }))))
  abrir('/portos/santos/navios')

  expect(
    await screen.findByRole('cell', { name: /Contêineres, 700 unidades \(estimado\)/ }),
  ).toBeVisible()
})

test.each(['navios', 'movimentacao'])('em %s, avisa que a previsão venceu', async (tela) => {
  const esperado = (nome: string, atraso_da_chegada_h: number | null) =>
    escala(nome, {
      situacao: 'ESPERADA',
      chegou_em: null,
      chegada_prevista: '2026-12-23T12:00:00Z',
      atraso_da_chegada_h,
    })
  servidor.use(
    http.get(`${PORTO}/painel`, () =>
      HttpResponse.json(
        painel({ fila: [], esperadas: [esperado('Aurora', 26.2), esperado('Boreal', null)] }),
      ),
    ),
  )
  abrir(`/portos/santos/${tela}`)

  const aurora = await screen.findByRole('row', { name: /Aurora/ })
  expect(aurora).toHaveTextContent('Atrasado há 26 h')
  expect(screen.getByRole('row', { name: /Boreal/ })).not.toHaveTextContent('Atrasado')
})
