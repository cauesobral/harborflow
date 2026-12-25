import { screen, within } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { beforeEach, expect, test } from 'vitest'
import { abrir } from '@/testes/abrir'
import { API, admin, marina, santos, servidor, visitante } from '@/testes/servidor'

const PORTO = `${API}/portos/santos`

beforeEach(() => {
  servidor.use(
    http.get(`${API}/sessao`, () => HttpResponse.json(admin)),
    http.get(`${API}/usuarios`, () => HttpResponse.json([admin, { ...marina, id: 'u2' }])),
  )
})

test('cria um operador ligado a um porto', async () => {
  let enviado: unknown
  servidor.use(
    http.post(`${API}/usuarios`, async ({ request }) => {
      enviado = await request.json()
      return HttpResponse.json({ ...marina, nome_usuario: 'joana' }, { status: 201 })
    }),
  )
  const usuario = abrir('/portos/santos/administracao')

  await usuario.click(await screen.findByRole('button', { name: 'Criar usuário' }))
  const janela = within(screen.getByRole('dialog'))
  await usuario.type(janela.getByLabelText('Nome de usuário'), 'joana')
  await usuario.type(janela.getByLabelText('Senha'), 'curta')
  await usuario.click(janela.getByRole('button', { name: 'Criar usuário' }))
  expect(await janela.findByText('Use ao menos 8 caracteres.')).toBeVisible()
  await usuario.type(janela.getByLabelText('Senha'), '-e-longa')
  await usuario.click(janela.getByRole('button', { name: 'Criar usuário' }))

  expect(await screen.findByText('Usuário joana criado.')).toBeVisible()
  expect(enviado).toEqual({
    nome_usuario: 'joana',
    senha: 'curta-e-longa',
    email: null,
    perfil: 'OPERADOR',
    porto_id: 'santos',
  })
})

test('editar sem senha mantém a atual', async () => {
  let enviado: unknown
  servidor.use(
    http.patch(`${API}/usuarios/u2`, async ({ request }) => {
      enviado = await request.json()
      return HttpResponse.json({ ...marina, ativo: false })
    }),
  )
  const usuario = abrir('/portos/santos/administracao/usuarios')

  await usuario.click(await screen.findByRole('button', { name: 'Editar marina' }))
  await usuario.click(screen.getByLabelText('Conta ativa'))
  await usuario.click(screen.getByRole('button', { name: 'Salvar' }))

  expect(await screen.findByText('Usuário marina atualizado.')).toBeVisible()
  expect(enviado).toEqual({
    perfil: 'OPERADOR',
    porto_id: 'santos',
    ativo: false,
    email: null,
    senha: null,
  })
})

test('salva os limites e mostra o vento também em km/h', async () => {
  let enviado: unknown
  servidor.use(
    http.patch(`${PORTO}/configuracao`, async ({ request }) => {
      enviado = await request.json()
      return HttpResponse.json(santos)
    }),
  )
  const usuario = abrir('/portos/santos/administracao/limites')

  const vento = await screen.findByLabelText('Vento crítico (m/s)')
  await usuario.clear(vento)
  await usuario.type(vento, '10')
  expect(screen.getByText('Equivale a 36,0 km/h.')).toBeVisible()
  await usuario.click(screen.getByRole('button', { name: 'Salvar limites' }))

  expect(await screen.findByText('Limites do Porto de Santos salvos.')).toBeVisible()
  expect(enviado).toEqual({
    limites: { vento_critico_ms: 10, chuva_critica_mm: 0.5, mare_minima_m: 1 },
  })
})

test('cadastrar berço exige ao menos uma carga', async () => {
  let enviado: unknown
  servidor.use(
    http.post(`${PORTO}/bercos`, async ({ request }) => {
      enviado = await request.json()
      return HttpResponse.json({}, { status: 201 })
    }),
  )
  const usuario = abrir('/portos/santos/bercos')

  await usuario.click(await screen.findByRole('button', { name: 'Cadastrar berço' }))
  await usuario.type(screen.getByLabelText('Identificador'), 'B3')
  await usuario.type(screen.getByLabelText('Maior navio que recebe (m)'), '250')
  await usuario.click(screen.getByRole('button', { name: 'Cadastrar' }))
  expect(await screen.findByText('Escolha ao menos uma carga.')).toBeVisible()
  await usuario.click(screen.getByLabelText('Granel sólido'))
  await usuario.type(screen.getByLabelText('Produtividade mínima de granel sólido'), '12000')
  await usuario.click(screen.getByRole('button', { name: 'Cadastrar' }))

  expect(await screen.findByText('B3 cadastrado.')).toBeVisible()
  expect(enviado).toEqual({
    identificador: 'B3',
    comprimento_max_m: 250,
    calado_max_m: null,
    tipos_carga: ['GRANEL_SOLIDO'],
    pranchas_minimas: { GRANEL_SOLIDO: 12000 },
    em_manutencao: false,
  })
})

test('o operador não abre as telas do administrador', async () => {
  servidor.use(http.get(`${API}/sessao`, () => HttpResponse.json(marina)))
  abrir('/portos/santos/administracao')

  expect(await screen.findByRole('heading', { name: /Próxima atracação/ })).toBeVisible()
  expect(screen.queryByRole('link', { name: 'Berços' })).not.toBeInTheDocument()
})

test('sem permissão, a tela do administrador leva ao painel do mesmo porto', async () => {
  const paranagua = { ...santos, id: 'paranagua', nome: 'Porto de Paranaguá' }
  servidor.use(
    http.get(`${API}/sessao`, () => HttpResponse.json(visitante)),
    http.get(`${API}/portos`, () => HttpResponse.json([paranagua, santos])),
  )
  abrir('/portos/santos/administracao/limites')

  expect(await screen.findByRole('heading', { name: /Próxima atracação/ })).toBeVisible()
  expect(screen.getByLabelText('Porto')).toHaveValue('santos')
})
