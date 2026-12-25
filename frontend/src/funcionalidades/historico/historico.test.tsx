import { screen, waitFor, within } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { beforeEach, expect, test } from 'vitest'
import { abrir } from '@/testes/abrir'
import { API, escala, servidor } from '@/testes/servidor'

const HISTORICO = `${API}/portos/santos/historico`

const atracacao = {
  berco_id: 'b1',
  berco_identificador: 'B1',
  inicio: '2026-12-24T14:00:00Z',
  fim: null,
  operador_id: 'u1',
  politica: null,
  paradas: [],
}
const NAVIOS = [
  escala('Boreal', { situacao: 'ATRACADA', atracacao }),
  escala('Aurora', {
    situacao: 'CONCLUIDA',
    atracacao: { ...atracacao, fim: '2026-12-24T20:00:00Z' },
  }),
]

let pedidos: URLSearchParams[]
const ultimo = () => pedidos.at(-1) as URLSearchParams

beforeEach(() => {
  pedidos = []
  servidor.use(
    http.get(HISTORICO, ({ request }) => {
      const query = new URL(request.url).searchParams
      pedidos.push(query)
      const situacoes = query.getAll('situacao')
      const escalas = NAVIOS.filter((e) => !situacoes.length || situacoes.includes(e.situacao))
      return HttpResponse.json({ total: escalas.length, escalas })
    }),
    http.get(`${HISTORICO}/opcoes`, () =>
      HttpResponse.json({
        navios: ['Aurora', 'Boreal', 'Cometa', 'Delta', 'Éris', 'Fênix', 'Gaia', 'Hera', 'Íris'],
        bercos: [
          { id: 'b1', identificador: 'B1' },
          { id: 'b2', identificador: 'B2' },
        ],
        cobertura: {
          historico_de: '2026-01-01',
          historico_ate: '2026-06-30',
          acompanhado_desde: '2026-12-25',
        },
      }),
    ),
  )
})

test('mostra o status e os horários de cada navio', async () => {
  abrir('/portos/santos/historico')

  expect(await screen.findByText('2 navios')).toBeVisible()
  const [, boreal, aurora] = screen.getAllByRole('row')
  expect(boreal).toHaveTextContent(/Boreal.*Atracado.*Granel sólido.*B1/)
  expect(aurora).toHaveTextContent(/Aurora.*Saiu/)
})

test('combina vários valores no mesmo filtro e limpa tudo', async () => {
  const usuario = abrir('/portos/santos/historico?pagina=2')

  await usuario.click(await screen.findByRole('button', { name: 'Status Todos' }))
  const lista = screen.getByRole('group', { name: 'Status' })
  await usuario.click(within(lista).getByLabelText('Na fila'))
  await usuario.click(within(lista).getByLabelText('Atracado'))

  expect(await screen.findByText('1 navio')).toBeVisible()
  expect(ultimo().getAll('situacao')).toEqual(['NA_FILA', 'ATRACADA'])
  expect(ultimo().get('pagina')).toBe('1')

  await usuario.keyboard('{Escape}')
  expect(screen.queryByRole('group', { name: 'Status' })).not.toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Status 2 selecionados' })).toHaveFocus()

  await usuario.click(screen.getByRole('button', { name: 'Limpar filtros' }))
  expect(await screen.findByText('2 navios')).toBeVisible()
  expect(screen.getByRole('button', { name: 'Status Todos' })).toBeVisible()
})

test('busca um navio na lista sem se importar com acentos e fecha ao clicar fora', async () => {
  const usuario = abrir('/portos/santos/historico')
  await screen.findByText('2 navios')

  await usuario.click(screen.getByRole('button', { name: 'Navio Todos' }))
  await usuario.type(await screen.findByRole('searchbox', { name: 'Buscar em Navio' }), 'eris')
  expect(screen.getAllByRole('checkbox')).toHaveLength(1)
  await usuario.click(screen.getByLabelText('Éris'))
  await usuario.click(screen.getByRole('heading', { level: 1 }))

  expect(screen.getByRole('button', { name: 'Navio Éris' })).toBeVisible()
  expect(screen.queryByRole('searchbox')).not.toBeInTheDocument()
  await waitFor(() => expect(ultimo().getAll('navio')).toEqual(['Éris']))
})

test('o endereço guarda os filtros, e o período inclui o último dia inteiro', async () => {
  abrir('/portos/santos/historico?berco=b2&situacao=INVENTADA&de=2026-12-01&ate=2026-12-24')

  expect(await screen.findByRole('button', { name: 'Berço B2' })).toBeVisible()
  expect(screen.getByRole('button', { name: 'Status Todos' })).toBeVisible()
  expect(screen.getByLabelText('Chegada até')).toHaveValue('2026-12-24')
  expect(ultimo().get('de')).toBe(new Date(2026, 11, 1).toISOString())
  expect(ultimo().get('ate')).toBe(new Date(2026, 11, 25).toISOString())
  expect(ultimo().has('situacao')).toBe(false)
})

test('diz de que dias faltam navios e o que os dados abertos não informam', async () => {
  servidor.use(
    http.get(HISTORICO, () =>
      HttpResponse.json({
        total: 1,
        escalas: [
          {
            ...escala('Zênite'),
            situacao: 'CONCLUIDA',
            do_historico: true,
            carga: { tipo: null, volume: null },
            atracacao: {
              ...atracacao,
              berco_id: null,
              berco_identificador: null,
              operador_id: null,
            },
          },
        ],
      }),
    ),
  )
  const usuario = abrir('/portos/santos/historico')

  expect(
    await screen.findByText(/chegadas de 01\/01\/2026 a 30\/06\/2026 e a partir de 25\/12\/2026/),
  ).toBeVisible()
  const [, zenite] = await screen.findAllByRole('row')
  expect(zenite).toHaveTextContent(/Zênite.*Saiu.*Não informado.*Não informado.*Dados abertos/)

  await usuario.click(within(zenite as HTMLElement).getByRole('button'))
  expect(await screen.findByText(/veio dos dados abertos/)).toBeVisible()
})

test('um período invertido é apontado, e não parece um porto sem navios', async () => {
  abrir('/portos/santos/historico?de=2026-06-30&ate=2026-06-01')

  expect(await screen.findByText(/^Período inválido/)).toBeVisible()
  expect(screen.getByLabelText('Chegada até')).toBeInvalid()
  expect(screen.queryByText('0 navios')).not.toBeInTheDocument()
  expect(pedidos).toEqual([])
})

test('sem a hora da chegada, a espera não é informada', async () => {
  servidor.use(
    http.get(HISTORICO, () =>
      HttpResponse.json({
        total: 2,
        escalas: [
          {
            ...escala('Aurora'),
            situacao: 'CONCLUIDA',
            chegou_em: null,
            atracacao: { ...atracacao, fim: '2026-12-25T14:00:00Z' },
            tempos: { espera_para_atracar_h: null, atracado_h: 24, total_no_porto_h: null },
          },
          escala('Boreal'),
        ],
      }),
    ),
  )
  abrir('/portos/santos/historico')

  const naoInformados = async (nome: RegExp) =>
    within(await screen.findByRole('row', { name: nome })).queryAllByText('Não informado')
  // Chegou e espera
  expect(await naoInformados(/Aurora/)).toHaveLength(2)
  // Quem está na fila ainda espera
  expect(await naoInformados(/Boreal/)).toHaveLength(0)
})
