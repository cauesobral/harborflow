import { screen } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { abrir } from '@/testes/abrir'
import { API, admin, marina, servidor } from '@/testes/servidor'

const joana = { ...marina, nome_usuario: 'joana', perfil: 'CONSULTA' as const, porto_id: null }
let marcar: (resposta: string) => void
let desenhos: number

/** Faz o papel do script do Google, que o jsdom não baixa. */
beforeEach(() => {
  desenhos = 0
  vi.spyOn(document.head, 'append').mockImplementation((...nos) => {
    window.grecaptcha = {
      ready: (pronto) => pronto(),
      render: (_, opcoes) => {
        marcar = opcoes.callback
        return desenhos++
      },
    }
    for (const no of nos) if (no instanceof HTMLScriptElement) no.onload?.(new Event('load'))
  })
  servidor.use(
    http.get(`${API}/sessao`, () => HttpResponse.json({ detail: '' }, { status: 401 })),
    http.get(`${API}/contas/opcoes`, () =>
      HttpResponse.json({
        recaptcha_chave: 'chave',
        google_cliente_id: null,
        cadastro: true,
        recuperacao: true,
      }),
    ),
  )
})
afterEach(() => vi.restoreAllMocks())

test('sem as chaves na API, o login não mostra o que está desligado', async () => {
  servidor.use(
    http.get(`${API}/contas/opcoes`, () =>
      HttpResponse.json({
        recaptcha_chave: null,
        google_cliente_id: null,
        cadastro: false,
        recuperacao: false,
      }),
    ),
  )
  abrir('/cadastro') // também leva ao login

  expect(await screen.findByRole('button', { name: 'Entrar' })).toBeEnabled()
  expect(screen.getAllByRole('link').map((link) => link.textContent)).toEqual([
    'Política de Privacidade',
    'Status do site',
  ])
  expect(desenhos).toBe(0)
})

test('o login exige a caixa e pede outra resposta depois de um erro', async () => {
  const recebidos: unknown[] = []
  servidor.use(
    http.post(`${API}/sessao`, async ({ request }) => {
      recebidos.push(await request.json())
      return HttpResponse.json({ detail: 'Usuário ou senha incorretos.' }, { status: 401 })
    }),
  )
  const usuario = abrir('/login')
  await screen.findByRole('link', { name: 'Criar nova conta' })
  await usuario.type(screen.getByLabelText('Usuário'), 'marina')
  await usuario.type(screen.getByLabelText('Senha'), 'errada')

  await usuario.click(screen.getByRole('button', { name: 'Entrar' }))
  expect(await screen.findByText('Marque a caixa “Não sou um robô”.')).toBeVisible()
  expect(recebidos).toEqual([])

  await vi.waitFor(() => expect(desenhos).toBe(1))
  marcar('resposta-1')
  await vi.waitFor(() => expect(screen.queryByText(/Marque a caixa/)).not.toBeInTheDocument())
  await usuario.click(screen.getByRole('button', { name: 'Entrar' }))
  expect(await screen.findByText('Usuário ou senha incorretos.')).toBeVisible()
  expect(recebidos).toEqual([{ nome_usuario: 'marina', senha: 'errada', recaptcha: 'resposta-1' }])
  await vi.waitFor(() => expect(desenhos).toBe(2))
})

test('pede o cadastro só com o e-mail, sem dizer se ele já tem conta', async () => {
  let recebido: unknown
  servidor.use(
    http.post(`${API}/contas`, async ({ request }) => {
      recebido = await request.json()
      return HttpResponse.json(null, { status: 202 })
    }),
  )
  const usuario = abrir('/login')

  await usuario.click(await screen.findByRole('link', { name: 'Criar nova conta' }))
  await usuario.type(await screen.findByLabelText('E-mail'), 'joana@example.com')
  await vi.waitFor(() => expect(desenhos).toBe(2))
  marcar('resposta')
  await usuario.click(screen.getByRole('button', { name: 'Enviar link' }))

  expect(await screen.findByRole('heading', { name: 'Confira seu e-mail' })).toBeVisible()
  expect(screen.getByText(/Enviamos um e-mail/)).toHaveTextContent('para joana@example.com')
  expect(recebido).toEqual({ email: 'joana@example.com', recaptcha: 'resposta' })
})

test('cria a conta pelo link e entra só para consulta', async () => {
  const recebidos: unknown[] = []
  servidor.use(
    http.post(`${API}/contas/confirmacao`, async ({ request }) => {
      recebidos.push(await request.json())
      return recebidos.length === 1
        ? HttpResponse.json({ detail: 'Já existe um usuário chamado joana.' }, { status: 409 })
        : HttpResponse.json(joana, { status: 201 })
    }),
  )
  const usuario = abrir('/confirmar-cadastro#codigo-do-email')

  await usuario.type(await screen.findByLabelText('Nome de usuário'), 'joana')
  await usuario.type(screen.getByLabelText('Senha'), 'cais-do-porto')
  await usuario.type(screen.getByLabelText('Repita a senha'), 'cais-do-port')
  await usuario.click(screen.getByRole('button', { name: 'Criar conta' }))
  expect(await screen.findByText('As senhas não são iguais.')).toBeVisible()
  await usuario.type(screen.getByLabelText('Repita a senha'), 'o')
  await usuario.click(screen.getByRole('button', { name: 'Criar conta' }))

  // O link continua valendo: basta escolher outro nome
  expect(await screen.findByRole('alert')).toHaveTextContent('Já existe um usuário chamado joana.')
  expect(screen.queryByRole('link', { name: 'Pedir outro link' })).not.toBeInTheDocument()
  await usuario.type(screen.getByLabelText('Nome de usuário'), '2')
  await usuario.click(screen.getByRole('button', { name: 'Criar conta' }))

  expect(await screen.findByText(/Sua conta é só para consulta/)).toBeVisible()
  expect(screen.queryByRole('button', { name: /Atracar/ })).not.toBeInTheDocument()
  expect(recebidos[1]).toEqual({
    token: 'codigo-do-email',
    nome_usuario: 'joana2',
    senha: 'cais-do-porto',
  })
})

test('link de cadastro vencido oferece pedir outro', async () => {
  servidor.use(
    http.post(`${API}/contas/confirmacao`, () =>
      HttpResponse.json({ detail: 'Este link expirou ou já foi usado.' }, { status: 422 }),
    ),
  )
  const usuario = abrir('/confirmar-cadastro#velho')

  await usuario.type(await screen.findByLabelText('Nome de usuário'), 'joana')
  await usuario.type(screen.getByLabelText('Senha'), 'cais-do-porto')
  await usuario.type(screen.getByLabelText('Repita a senha'), 'cais-do-porto')
  await usuario.click(screen.getByRole('button', { name: 'Criar conta' }))

  expect(await screen.findByRole('alert')).toHaveTextContent('Este link expirou')
  expect(screen.getByRole('link', { name: 'Pedir outro link' })).toHaveAttribute(
    'href',
    '/cadastro',
  )
})

test('pede o link sem dizer se o e-mail tem conta', async () => {
  servidor.use(
    http.post(`${API}/contas/recuperacao`, () => HttpResponse.json(null, { status: 202 })),
  )
  const usuario = abrir('/login')

  await usuario.click(await screen.findByRole('link', { name: 'Esqueci a senha' }))
  await usuario.type(await screen.findByLabelText('E-mail'), 'marina@example.com')
  await vi.waitFor(() => expect(desenhos).toBe(2))
  marcar('resposta')
  await usuario.click(screen.getByRole('button', { name: 'Enviar link' }))

  expect(await screen.findByRole('heading', { name: 'Confira seu e-mail' })).toBeVisible()
  expect(screen.getByText(/tiver uma conta/)).toHaveTextContent('Se marina@example.com tiver')
})

test('troca a senha pelo link, mesmo com outra sessão aberta', async () => {
  let recebido: unknown
  servidor.use(
    http.get(`${API}/sessao`, () => HttpResponse.json(admin)),
    http.post(`${API}/contas/nova-senha`, async ({ request }) => {
      recebido = await request.json()
      return HttpResponse.json(marina)
    }),
  )
  const usuario = abrir('/nova-senha#codigo-do-email')

  await usuario.type(await screen.findByLabelText('Nova senha'), 'senha-nova-123')
  await usuario.type(screen.getByLabelText('Repita a senha'), 'senha-nova-123')
  await usuario.click(screen.getByRole('button', { name: 'Trocar senha e entrar' }))

  expect(await screen.findByText('Senha trocada.')).toBeVisible()
  expect(await screen.findByText('marina')).toBeVisible()
  expect(recebido).toEqual({ token: 'codigo-do-email', senha: 'senha-nova-123' })
})

test('link vencido é avisado antes de pedir a senha', async () => {
  servidor.use(
    http.post(`${API}/contas/nova-senha/conferencia`, () =>
      HttpResponse.json({ detail: 'Este link expirou ou já foi usado.' }, { status: 422 }),
    ),
  )
  abrir('/nova-senha#velho')

  expect(await screen.findByRole('alert')).toHaveTextContent('Este link expirou')
  expect(screen.getByRole('link', { name: 'Pedir outro link' })).toBeVisible()
  expect(screen.queryByLabelText('Nova senha')).not.toBeInTheDocument()
})

test('link que vence enquanto a senha é digitada oferece pedir outro', async () => {
  servidor.use(
    http.post(`${API}/contas/nova-senha`, () =>
      HttpResponse.json({ detail: 'Este link expirou ou já foi usado.' }, { status: 422 }),
    ),
  )
  const usuario = abrir('/nova-senha#velho')

  await usuario.type(await screen.findByLabelText('Nova senha'), 'senha-nova-123')
  await usuario.type(screen.getByLabelText('Repita a senha'), 'senha-nova-123')
  await usuario.click(screen.getByRole('button', { name: 'Trocar senha e entrar' }))

  expect(await screen.findByRole('alert')).toHaveTextContent('Este link expirou')
  expect(screen.getByRole('link', { name: 'Pedir outro link' })).toBeVisible()
})
