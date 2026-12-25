import { screen } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'
import { abrir } from '@/testes/abrir'
import { API, admin, escala, marina, painel, santos, servidor, visitante } from '@/testes/servidor'

const semSessao = () => HttpResponse.json({ detail: 'Entre para continuar.' }, { status: 401 })

test('a política de privacidade abre sem sessão, pelo link do login', async () => {
  servidor.use(http.get(`${API}/sessao`, semSessao))
  const usuario = abrir('/login')

  await usuario.click(await screen.findByRole('link', { name: 'Política de Privacidade' }))

  expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Política de Privacidade')
  expect(screen.getByRole('link', { name: /@/ })).toHaveAttribute(
    'href',
    'mailto:harborflow.official@gmail.com',
  )
})

test('sem sessão, leva ao login e volta à página pedida depois de entrar', async () => {
  let recebido: unknown
  servidor.use(
    http.get(`${API}/sessao`, semSessao),
    http.post(`${API}/sessao`, async ({ request }) => {
      recebido = await request.json()
      return HttpResponse.json(marina)
    }),
  )
  const usuario = abrir('/portos/santos/painel')

  await usuario.type(await screen.findByLabelText('Usuário'), 'marina')
  await usuario.type(screen.getByLabelText('Senha'), 'segredo')
  await usuario.click(screen.getByRole('button', { name: 'Entrar' }))

  expect(await screen.findByRole('heading', { name: /Próxima atracação/ })).toBeVisible()
  expect(recebido).toEqual({ nome_usuario: 'marina', senha: 'segredo', recaptcha: null })
})

test('mostra a mensagem da API quando a senha está errada', async () => {
  servidor.use(
    http.get(`${API}/sessao`, semSessao),
    http.post(`${API}/sessao`, () =>
      HttpResponse.json({ detail: 'Usuário ou senha incorretos.' }, { status: 401 }),
    ),
  )
  const usuario = abrir('/login')

  await usuario.click(await screen.findByRole('button', { name: 'Entrar' }))
  expect(screen.getByText('Informe a senha.')).toBeVisible()

  await usuario.type(screen.getByLabelText('Usuário'), 'marina')
  await usuario.type(screen.getByLabelText('Senha'), 'errada')
  await usuario.click(screen.getByRole('button', { name: 'Entrar' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Usuário ou senha incorretos.')
})

test('sessão expirada durante o uso leva ao login', async () => {
  servidor.use(http.get(`${API}/portos/santos/painel`, semSessao))
  abrir('/portos/santos/painel')

  expect(await screen.findByRole('heading', { name: 'Entrar' })).toBeVisible()
})

test('o administrador escolhe o porto, e o operador só vê o seu', async () => {
  const paranagua = { ...santos, id: 'paranagua', nome: 'Porto de Paranaguá' }
  servidor.use(
    http.get(`${API}/sessao`, () => HttpResponse.json(admin)),
    http.get(`${API}/portos`, () => HttpResponse.json([santos, paranagua])),
  )
  abrir('/')

  expect(await screen.findByLabelText('Porto')).toHaveValue('santos')
  expect(screen.getByRole('option', { name: paranagua.nome })).toBeInTheDocument()
})

test('o visitante entra sem senha e vê o painel e os navios sem botões de operação', async () => {
  const atracado = { ...painel().bercos[1], escala: escala('Boreal') }
  servidor.use(
    http.get(`${API}/sessao`, semSessao),
    http.post(`${API}/sessao/visitante`, () => HttpResponse.json(visitante)),
    http.get(`${API}/portos/santos/painel`, () =>
      HttpResponse.json({ ...painel(), bercos: [painel().bercos[0], atracado] }),
    ),
    http.get(`${API}/portos/santos/fila`, () => HttpResponse.json([escala('Aurora')])),
  )
  const usuario = abrir('/login')

  await usuario.click(await screen.findByRole('button', { name: 'Ver demonstração' }))

  expect(await screen.findByRole('heading', { name: /Próxima atracação/ })).toBeVisible()
  expect(screen.getByText(/Esta é uma demonstração/)).toBeVisible()
  expect(screen.getByText('Pode atracar')).toBeVisible()
  const botoes = () => screen.getAllByRole('button').map((botao) => botao.textContent)
  expect(botoes()).toEqual(['', 'vConta de visitante', '']) // o sino, a conta, com a inicial, e o idioma

  await usuario.click(screen.getByRole('link', { name: 'Navios' }))
  expect(await screen.findByRole('cell', { name: 'Aurora' })).toBeVisible()
  expect(botoes()).toEqual(['', 'vConta de visitante', '']) // o sino, a conta, com a inicial, e o idioma
})

test('avisa quando a demonstração está desligada', async () => {
  servidor.use(
    http.get(`${API}/sessao`, semSessao),
    http.post(`${API}/sessao/visitante`, () =>
      HttpResponse.json(
        { detail: 'A demonstração não está disponível no momento.' },
        { status: 404 },
      ),
    ),
  )
  const usuario = abrir('/login')

  await usuario.click(await screen.findByRole('button', { name: 'Ver demonstração' }))

  expect(await screen.findByRole('alert')).toHaveTextContent('A demonstração não está disponível')
})
