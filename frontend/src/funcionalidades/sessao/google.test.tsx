import { act, screen } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { abrir } from '@/testes/abrir'
import { API, marina, servidor } from '@/testes/servidor'

const lia = { ...marina, nome_usuario: 'lia', perfil: 'CONSULTA' as const, porto_id: null }
const AVISO = 'Já existe uma conta com o e-mail lia@example.com.'
let bloqueado: boolean
let desenhos: number
let inicios: string[]
let recebidos: unknown[]
// O site inicia o script uma só vez, então o retorno vale para todos os testes
let escolherConta: (credencial: string) => void
let clicarNoBotao: () => void

/** Faz o papel do script do Google, que o jsdom não baixa. */
beforeEach(() => {
  bloqueado = false
  desenhos = 0
  inicios = []
  recebidos = []
  window.google = {
    accounts: {
      id: {
        initialize: ({ client_id, callback }) => {
          inicios.push(client_id)
          escolherConta = (credential) => callback({ credential })
        },
        renderButton: (_, { click_listener }) => {
          clicarNoBotao = click_listener
          desenhos++
        },
      },
    },
  }
  vi.spyOn(document.head, 'append').mockImplementation((...nos) => {
    for (const no of nos) {
      if (!(no instanceof HTMLScriptElement)) continue
      if (bloqueado) no.onerror?.(new Event('error'))
      else no.onload?.(new Event('load'))
    }
  })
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
afterEach(() => vi.restoreAllMocks())

function responder(...respostas: [corpo: object, status: number][]) {
  servidor.use(
    http.post(`${API}/sessao/google`, async ({ request }) => {
      recebidos.push(await request.json())
      const [corpo, status] = respostas.shift() ?? [lia, 200]
      return HttpResponse.json(corpo, { status })
    }),
  )
}

// Primeiro, porque depois o script já está carregado
test('avisa quando o navegador bloqueia o botão e tenta de novo na próxima tela', async () => {
  bloqueado = true
  const usuario = abrir('/login')
  expect(await screen.findByText(/O botão do Google não carregou/)).toBeVisible()
  expect(screen.getByRole('button', { name: 'Entrar' })).toBeEnabled()

  bloqueado = false
  await usuario.click(screen.getByRole('link', { name: 'Criar nova conta' }))

  await vi.waitFor(() => expect(desenhos).toBe(1))
  expect(inicios).toEqual(['cliente'])
})

test('entra com a conta escolhida no Google', async () => {
  responder([lia, 200])
  abrir('/login')
  await vi.waitFor(() => expect(desenhos).toBe(1))

  act(() => clicarNoBotao())
  expect(screen.getByText(/permita pop-ups/)).toBeVisible()
  act(() => escolherConta('credencial'))
  expect(screen.queryByText(/permita pop-ups/)).not.toBeInTheDocument()

  expect(await screen.findByText(/Sua conta é só para consulta/)).toBeVisible()
  expect(recebidos).toEqual([{ credencial: 'credencial' }])
})

test('pede a senha uma vez para ligar a conta que já existe', async () => {
  responder([{ detail: AVISO }, 409], [{ detail: 'Usuário ou senha incorretos.' }, 401])
  const usuario = abrir('/cadastro')
  await vi.waitFor(() => expect(desenhos).toBe(1))
  act(() => escolherConta('credencial'))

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

test('mostra outros erros e permite voltar da ligação', async () => {
  responder([{ detail: 'Sua conta está desativada.' }, 403], [{ detail: AVISO }, 409])
  const usuario = abrir('/login')
  await vi.waitFor(() => expect(desenhos).toBe(1))

  act(() => escolherConta('credencial'))
  expect(await screen.findByText('Sua conta está desativada.')).toBeVisible()
  act(() => escolherConta('credencial'))
  await usuario.click(await screen.findByRole('button', { name: 'Voltar' }))

  expect(await screen.findByRole('heading', { name: 'Entrar' })).toBeVisible()
  await vi.waitFor(() => expect(desenhos).toBe(2))
})
