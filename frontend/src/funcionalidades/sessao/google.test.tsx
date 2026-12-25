import { screen } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { beforeEach, expect, test } from 'vitest'
import { abrir } from '@/testes/abrir'
import { API, marina, servidor } from '@/testes/servidor'

const lia = { ...marina, nome_usuario: 'lia', perfil: 'CONSULTA' as const, porto_id: null }
const AVISO = 'Já existe uma conta com o e-mail lia@example.com.'
const NAO_CONCLUIU = /A entrada com o Google não foi concluída/
let recebidos: unknown[]

beforeEach(() => {
  recebidos = []
  sessionStorage.setItem('entrada-google', JSON.stringify({ estado: 'meu' }))
  servidor.use(
    http.get(`${API}/sessao`, () => HttpResponse.json({ detail: '' }, { status: 401 })),
    http.get(`${API}/contas/opcoes`, () =>
      HttpResponse.json({
        recaptcha_chave: null,
        google_cliente_id: 'cliente',
        cadastro: true,
        recuperacao: true,
      }),
    ),
  )
})

function responder(...respostas: [corpo: object, status: number][]) {
  servidor.use(
    http.post(`${API}/sessao/google`, async ({ request }) => {
      recebidos.push(await request.json())
      const [corpo, status] = respostas.shift() ?? [lia, 200]
      return HttpResponse.json(corpo, { status })
    }),
  )
}

test.each(['/login', '/cadastro'])('leva de %s à página do Google', async (tela) => {
  const usuario = abrir(tela)
  const link = await screen.findByRole('link', { name: 'Continuar com o Google' })
  const endereco = new URL(link.getAttribute('href') ?? '')

  expect(endereco.origin).toBe('https://accounts.google.com')
  expect(Object.fromEntries(endereco.searchParams)).toMatchObject({
    client_id: 'cliente',
    redirect_uri: `${window.location.origin}/login`,
    response_type: 'id_token',
    scope: 'openid email profile',
    prompt: 'select_account',
    hl: 'pt-BR',
  })

  link.addEventListener('click', (evento) => evento.preventDefault()) // o jsdom não navega
  await usuario.click(link)
  expect(JSON.parse(sessionStorage.getItem('entrada-google') ?? '')).toEqual({
    estado: endereco.searchParams.get('state'),
  })
})

test('entra ao voltar do Google e não aceita a mesma volta duas vezes', async () => {
  responder([lia, 200])
  abrir('/login#state=meu&id_token=credencial')

  expect(await screen.findByText(/Sua conta é só para consulta/)).toBeVisible()
  expect(recebidos).toEqual([{ credencial: 'credencial' }])
  expect(sessionStorage.getItem('entrada-google')).toBeNull()
})

test('volta à página que a pessoa queria abrir', async () => {
  sessionStorage.setItem(
    'entrada-google',
    JSON.stringify({ estado: 'meu', de: '/portos/santos/historico' }),
  )
  responder([lia, 200])
  abrir('/login#state=meu&id_token=credencial')

  expect(await screen.findByRole('heading', { name: 'Histórico' })).toBeVisible()
})

test.each([
  ['quem desistiu', '#error=access_denied&state=meu'],
  ['uma volta que não saiu deste navegador', '#state=outro&id_token=credencial'],
])('avisa %s', async (_, retorno) => {
  abrir(`/login${retorno}`)

  expect(await screen.findByText(NAO_CONCLUIU)).toBeVisible()
  expect(recebidos).toEqual([])
})

test('pede a senha uma vez para ligar a conta que já existe', async () => {
  responder([{ detail: AVISO }, 409], [{ detail: 'Usuário ou senha incorretos.' }, 401])
  const usuario = abrir('/login#state=meu&id_token=credencial')

  expect(await screen.findByRole('heading', { name: 'Ligar ao Google' })).toBeVisible()
  expect(screen.getByText(AVISO)).toBeVisible()
  await usuario.click(screen.getByRole('button', { name: 'Ligar e entrar' }))
  expect(await screen.findByText('Informe a senha.')).toBeVisible()

  await usuario.type(screen.getByLabelText('Senha'), 'errada')
  await usuario.click(screen.getByRole('button', { name: 'Ligar e entrar' }))
  expect(await screen.findByText('Usuário ou senha incorretos.')).toBeVisible()
  await usuario.click(screen.getByRole('button', { name: 'Ligar e entrar' }))

  expect(await screen.findByText(/Sua conta é só para consulta/)).toBeVisible()
  expect(recebidos.at(-1)).toEqual({ credencial: 'credencial', senha: 'errada' })
})

test('permite voltar da ligação', async () => {
  responder([{ detail: AVISO }, 409])
  const usuario = abrir('/login#state=meu&id_token=credencial')
  await usuario.click(await screen.findByRole('button', { name: 'Voltar' }))

  expect(await screen.findByRole('heading', { name: 'Entrar' })).toBeVisible()
  expect(screen.getByRole('link', { name: 'Continuar com o Google' })).toBeVisible()
})

test('mostra os outros erros da API', async () => {
  responder([{ detail: 'Sua conta está desativada.' }, 403])
  abrir('/login#state=meu&id_token=credencial')

  expect(await screen.findByText('Sua conta está desativada.')).toBeVisible()
})
