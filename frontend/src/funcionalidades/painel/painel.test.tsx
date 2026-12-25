import { cleanup, screen, waitFor, within } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'
import type { Berco, Painel } from '@/api/cliente'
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
  const janela = within(screen.getByRole('dialog'))
  const horario = janela.getByLabelText('Data e hora da atracação')
  await usuario.clear(horario)
  await usuario.type(horario, '2026-12-24T09:30')
  await usuario.click(janela.getByRole('button', { name: 'Atracar' }))

  expect(await screen.findByText('Aurora atracou no B1.')).toBeVisible()
  expect(await screen.findByText('Nenhuma atracação possível agora')).toBeVisible()
  expect(enviados).toEqual([
    {
      escala_id: 'Aurora',
      berco_id: 'b1',
      politica: 'TIPO_DE_ATRACACAO',
      ocorrido_em: new Date('2026-12-24T09:30').toISOString(),
      praticos: 1,
      rebocadores: null,
    },
  ])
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

test('fora da ordem, só atraca com um motivo', async () => {
  comPainel({ fila: [escala('Aurora', { exige_motivo_em: ['b2'] })], sugestao: null })
  let enviado: unknown
  servidor.use(
    http.post(`${PORTO}/atracacoes`, async ({ request }) => {
      enviado = await request.json()
      return HttpResponse.json(escala('Aurora'), { status: 201 })
    }),
  )
  const usuario = abrir('/portos/santos/painel')

  await usuario.click(await screen.findByRole('button', { name: 'Atracar Aurora' }))
  const janela = within(screen.getByRole('dialog'))
  expect(janela.queryByLabelText(/Motivo/)).not.toBeInTheDocument()
  await usuario.selectOptions(janela.getByLabelText('Berço'), 'b2')
  const acao = janela.getByRole('button', { name: 'Atracar' })
  expect(acao).toBeDisabled()
  await usuario.type(janela.getByLabelText(/Motivo/), 'Carga perecível')
  await usuario.click(acao)

  await waitFor(() => expect(enviado).toMatchObject({ motivo: 'Carga perecível' }))
})

test('explica por que cada navio não pode atracar', async () => {
  comPainel({
    fila: [
      escala('Fundo', { bloqueios: ['MARE'] }),
      escala('Longo', { cabe_no_porto: false, bercos_livres: [] }),
      escala('Paciente', { bercos_livres: [] }),
      escala('Preso', { anuencias_pendentes: ['ANVISA', 'MARINHA'] }),
    ],
  })
  abrir('/portos/santos/painel')

  const linha = async (nome: string) =>
    (await screen.findByRole('heading', { name: nome })).closest('li')
  expect(await linha('Fundo')).toHaveTextContent('Calado alto demais')
  expect(await linha('Longo')).toHaveTextContent('Sem berço compatível')
  expect(await linha('Paciente')).toHaveTextContent('Espera um berço')
  expect(await linha('Preso')).toHaveTextContent('Falta liberar: Anvisa e Marinha')
})

test('sem previsão, informa que não avaliou o risco', async () => {
  comPainel({ clima: null, mare: null, fila: [escala('Aurora', { risco: 'NAO_AVALIADO' })] })
  abrir('/portos/santos/painel')

  expect(await screen.findAllByText('Não avaliado')).toHaveLength(4)
  expect(screen.getByText('Risco não avaliado')).toBeVisible()
  expect(screen.getByText(/Sem previsão de maré: confira/)).toBeVisible()
})

test('o cais oferece o próximo passo de cada navio atracado', async () => {
  const boreal = escala('Boreal', { situacao: 'ATRACADA', proximos_eventos: ['FIM_DA_OPERACAO'] })
  const [b1, b2] = painel().bercos as [Berco, Berco]
  comPainel({ bercos: [{ ...b1, escala: boreal }, b2] })
  let enviado: unknown
  servidor.use(
    http.post(`${PORTO}/escalas/Boreal/eventos`, async ({ request }) => {
      enviado = await request.json()
      return HttpResponse.json(boreal)
    }),
  )
  const usuario = abrir('/portos/santos/painel')

  await usuario.click(await screen.findByRole('button', { name: 'Encerrar operação: Boreal' }))
  expect(enviado).toBeUndefined()
  const janela = within(screen.getByRole('dialog'))
  await usuario.click(janela.getByRole('button', { name: 'Encerrar operação' }))

  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  expect(enviado).toMatchObject({ evento: 'FIM_DA_OPERACAO' })
})

test('sem nenhuma leitura do porto, não afirma que ele está vazio', async () => {
  servidor.use(
    http.get(`${PORTO}/painel`, () => HttpResponse.json(painel({ fila: [], sugestao: null }))),
    http.post(`${PORTO}/importacao`, () =>
      HttpResponse.json({
        disponivel: true,
        atualizada_em: null,
        importou: false,
        falhou: true,
      }),
    ),
  )
  abrir('/portos/santos/painel')

  expect(await screen.findByText(/^Sem informação de quem está no porto agora/)).toBeVisible()
  expect(screen.queryByText('Livre')).not.toBeInTheDocument()
  expect(screen.queryByText('Nenhum navio espera atracação.')).not.toBeInTheDocument()
})

test('mostra o que o porto não informa e o berço ocupado sem carga', async () => {
  const dados = painel()
  const [b1, b2] = dados.bercos as [Berco, Berco]
  const atracado = {
    ...escala('Boreal', { situacao: 'ATRACADA' }),
    navio: { nome: 'Boreal', comprimento_m: null, capacidade: null },
    calado_m: null,
  }
  servidor.use(
    http.get(`${PORTO}/painel`, () =>
      HttpResponse.json({
        ...dados,
        fila: [escala('Aurora', { calado_m: null, bercos_livres: [] })],
        sugestao: null,
        bercos: [
          { ...b1, identificador: '205', comprimento_max_m: null, escala: atracado },
          { ...b2, ocupado_por: 'Draga' },
        ],
      }),
    ),
  )
  abrir('/portos/santos/painel')

  expect(await screen.findByText('berço 205')).toBeVisible()
  expect(screen.getByText('calado não informado')).toBeVisible()
  expect(screen.getByText('Draga')).toBeVisible()
  expect(screen.getByText('sem carga a operar')).toBeVisible()
  expect(screen.getByText('Calado não informado')).toBeVisible()
  expect(screen.getByText('Faltam medidas do navio')).toBeVisible()
  expect(screen.queryByText('Livre')).not.toBeInTheDocument()
})

test('o cais também aparece em grade, e a escolha vale na próxima visita', async () => {
  const [b1, b2] = painel().bercos as [Berco, Berco]
  const boreal = escala('Boreal', { situacao: 'ATRACADA', proximos_eventos: ['FIM_DA_OPERACAO'] })
  comPainel({ bercos: [{ ...b1, escala: boreal }, b2], sugestao: null })
  const usuario = abrir('/portos/santos/painel')
  const cais = within(await screen.findByRole('region', { name: 'Cais' }))
  expect(cais.getByRole('region', { name: 'Desenho' })).toBeVisible()

  await usuario.click(cais.getByRole('button', { name: 'Grade' }))
  const grade = within(cais.getByRole('list', { name: 'Grade' }))
  expect(grade.getAllByRole('listitem')).toHaveLength(2)
  expect(grade.getByRole('button', { name: 'Encerrar operação: Boreal' })).toBeVisible()

  await usuario.click(cais.getByRole('button', { name: 'Só os livres (1)' }))
  expect(grade.getByText('B2')).toBeVisible()
  expect(grade.queryByText('B1')).toBeNull()

  cleanup()
  abrir('/portos/santos/painel')
  expect(await screen.findByRole('list', { name: 'Grade' })).toBeVisible()
})

test('sem sugestão, diz o que impede a fila e quem está mais perto de atracar', async () => {
  comPainel({
    fila: [escala('Aurora'), escala('Boreal')],
    sugestao: null,
    sem_sugestao: {
      impedimentos: [
        { tipo: 'ANUENCIAS', navios: 2 },
        { tipo: 'CAPACIDADE', navios: 1 },
      ],
      mais_perto: { escala_id: 'Boreal', navio: 'Boreal', faltas: ['ANUENCIAS'], berco: '205' },
    },
  })
  abrir('/portos/santos/painel')

  const sugestao = await screen.findByRole('region', { name: 'Nenhuma atracação possível agora' })
  expect(sugestao).toHaveTextContent(
    'O que impede os navios da fila (2): anuências pendentes (2) e capacidade não informada (1).',
  )
  expect(sugestao).toHaveTextContent(
    'O mais perto de atracar é o Boreal. O que falta resolver: anuências pendentes. Há um berço livre que o aceita: berço 205.',
  )
  expect(sugestao).toHaveTextContent('precisa ser informado por um operador')
})
