import { screen } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'
import { abrir } from '@/testes/abrir'
import { API, admin, marina, santos, servidor } from '@/testes/servidor'

const semSessao = () => HttpResponse.json({ detail: 'Entre para continuar.' }, { status: 401 })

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
  expect(recebido).toEqual({ nome_usuario: 'marina', senha: 'segredo' })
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
  const rio = { ...santos, id: 'rio', nome: 'Porto do Rio de Janeiro' }
  servidor.use(
    http.get(`${API}/sessao`, () => HttpResponse.json(admin)),
    http.get(`${API}/portos`, () => HttpResponse.json([santos, rio])),
  )
  abrir('/')

  expect(await screen.findByLabelText('Porto')).toHaveValue('santos')
  expect(screen.getByRole('option', { name: rio.nome })).toBeInTheDocument()
})
