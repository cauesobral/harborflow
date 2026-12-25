import { screen, waitFor, within } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import type { Conta } from '@/api/cliente'
import { abrir } from '@/testes/abrir'
import { API, marina, servidor, visitante } from '@/testes/servidor'

const CONFIGURACOES = '/portos/santos/configuracoes'
const comEmail: Conta = { ...marina, email: 'marina@example.com' }
let recebidos: unknown[]

beforeEach(() => {
  recebidos = []
})
afterEach(() => vi.unstubAllGlobals())

function conectar(conta: Conta) {
  servidor.use(http.get(`${API}/sessao`, () => HttpResponse.json(conta)))
}

function responder(metodo: 'patch' | 'put' | 'post', caminho: string, corpo: object, status = 200) {
  servidor.use(
    http[metodo](`${API}/conta${caminho}`, async ({ request }) => {
      recebidos.push(await request.json())
      return status === 204
        ? new HttpResponse(null, { status })
        : HttpResponse.json(corpo, { status })
    }),
  )
}

async function abrirMenu(nome = 'marina') {
  const usuario = abrir('/portos/santos/painel')
  await usuario.click(await screen.findByRole('button', { name: `Conta de ${nome}` }))
  return usuario
}

test('o menu abre pelo nome, mostra as opções e fecha com Esc', async () => {
  const usuario = await abrirMenu()

  const menu = screen.getByRole('region', { name: 'Opções da conta' })
  expect(
    within(menu)
      .getAllByRole('listitem')
      .map((item) => item.textContent),
  ).toEqual([
    'Alterar imagem da conta',
    'Configurações',
    'Termos de privacidade',
    'Excluir minha conta',
    'Sair',
  ])

  await usuario.keyboard('{Escape}')
  expect(menu).not.toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Conta de marina' })).toHaveFocus()
})

test('sair leva ao login', async () => {
  servidor.use(http.delete(`${API}/sessao`, () => new HttpResponse(null, { status: 204 })))
  const usuario = await abrirMenu()

  await usuario.click(screen.getByRole('button', { name: 'Sair' }))

  expect(await screen.findByRole('heading', { name: 'Entrar' })).toBeVisible()
})

test('o visitante vê as opções, mas não altera a conta de todos', async () => {
  conectar(visitante)
  servidor.use(
    http.get(`${API}/contas/opcoes`, () =>
      HttpResponse.json({
        recaptcha_chave: null,
        google_cliente_id: null,
        cadastro: true,
        recuperacao: true,
      }),
    ),
  )
  const usuario = await abrirMenu('visitante')

  await usuario.click(screen.getByRole('button', { name: 'Excluir minha conta' }))
  expect(screen.getByRole('dialog')).toHaveTextContent('Todos os visitantes usam esta mesma conta')
  expect(screen.queryByLabelText('Senha atual')).not.toBeInTheDocument()

  await usuario.click(await screen.findByRole('link', { name: 'Criar minha conta' }))
  expect(await screen.findByRole('heading', { name: 'Criar nova conta' })).toBeVisible()
})

test('as configurações do visitante só explicam', async () => {
  conectar(visitante)
  abrir(CONFIGURACOES)

  expect(await screen.findByText(/Todos os visitantes usam esta mesma conta/)).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Salvar dados' })).not.toBeInTheDocument()
})

test('exclui a conta com a senha e volta ao login', async () => {
  responder('post', '/exclusao', { detail: 'A senha atual está incorreta.' }, 403)
  const usuario = await abrirMenu()
  await usuario.click(screen.getByRole('button', { name: 'Excluir minha conta' }))
  const excluir = screen.getByRole('button', { name: 'Excluir conta' })
  expect(excluir).toBeDisabled()

  await usuario.type(screen.getByLabelText('Senha atual'), 'segredo')
  await usuario.click(excluir)
  expect(await screen.findByRole('alert')).toHaveTextContent('A senha atual está incorreta.')

  responder('post', '/exclusao', {}, 204)
  await usuario.click(excluir)
  expect(await screen.findByRole('heading', { name: 'Entrar' })).toBeVisible()
  expect(await screen.findByText('Sua conta foi excluída.')).toBeVisible()
  expect(recebidos).toEqual([{ confirmacao: 'segredo' }, { confirmacao: 'segredo' }])
})

test('quem só entra com o Google confirma com o nome e não troca e-mail nem senha', async () => {
  conectar({ ...comEmail, tem_senha: false })
  const usuario = abrir(CONFIGURACOES)

  expect(await screen.findByLabelText('E-mail')).toHaveAttribute('readonly')
  expect(screen.getByText(/ainda não tem uma senha do HarborFlow/)).toBeVisible()
  await usuario.click(screen.getByRole('button', { name: 'Excluir minha conta' }))

  expect(screen.getByText('Digite marina para confirmar.')).toBeVisible()
})

test('envia só o que mudou e pede a senha para trocar o e-mail', async () => {
  conectar(comEmail)
  responder('patch', '', { ...comEmail, nome_usuario: 'mari' })
  const usuario = abrir(CONFIGURACOES)
  const nome = await screen.findByLabelText('Nome de usuário')

  await usuario.clear(nome)
  await usuario.type(nome, 'mari')
  await usuario.click(screen.getByRole('button', { name: 'Salvar dados' }))
  expect(await screen.findByRole('button', { name: 'Conta de mari' })).toBeVisible()
  expect(recebidos).toEqual([{ nome_usuario: 'mari' }])

  await usuario.type(screen.getByLabelText('E-mail'), '.br')
  await usuario.click(screen.getByRole('button', { name: 'Salvar dados' }))
  expect(await screen.findByText('Informe a senha para trocar o e-mail.')).toBeVisible()
  await usuario.type(screen.getByLabelText('Senha, para trocar o e-mail'), 'segredo')
  await usuario.click(screen.getByRole('button', { name: 'Salvar dados' }))
  await waitFor(() =>
    expect(recebidos.at(-1)).toEqual({
      email: 'marina@example.com.br',
      senha_atual: 'segredo',
    }),
  )
})

test('troca a senha', async () => {
  responder('put', '/senha', marina)
  const usuario = abrir(CONFIGURACOES)
  await usuario.type(await screen.findByLabelText('Senha atual'), 'segredo')
  await usuario.type(screen.getByLabelText('Nova senha'), 'senha-nova-123')
  await usuario.type(screen.getByLabelText('Repita a nova senha'), 'diferente')
  await usuario.click(screen.getByRole('button', { name: 'Trocar senha' }))
  expect(await screen.findByText('As senhas não são iguais.')).toBeVisible()

  await usuario.clear(screen.getByLabelText('Repita a nova senha'))
  await usuario.type(screen.getByLabelText('Repita a nova senha'), 'senha-nova-123')
  await usuario.click(screen.getByRole('button', { name: 'Trocar senha' }))

  expect(await screen.findByText(/^Senha trocada/)).toBeVisible()
  expect(recebidos).toEqual([{ senha_atual: 'segredo', senha_nova: 'senha-nova-123' }])
})

test('avisa quando o arquivo não é uma imagem e remove a imagem atual', async () => {
  // O jsdom não abre imagens; o envio de verdade é conferido no teste do navegador
  vi.stubGlobal('createImageBitmap', () => Promise.reject(new Error('formato')))
  conectar({ ...marina, foto_em: '2026-12-25T12:00:00Z' })
  servidor.use(http.delete(`${API}/conta/foto`, () => HttpResponse.json(marina)))
  const usuario = await abrirMenu()
  const botao = screen.getByRole('button', { name: 'Conta de marina' })
  expect(botao.querySelector('img')).toHaveAttribute(
    'src',
    '/api/v1/conta/foto?v=2026-12-25T12%3A00%3A00Z',
  )
  await usuario.click(screen.getByRole('button', { name: 'Alterar imagem da conta' }))

  const arquivo = new File(['x'], 'quebrada.png', { type: 'image/png' })
  await usuario.upload(screen.getByLabelText('Escolher imagem'), arquivo)
  expect(await screen.findByText(/Não foi possível abrir este arquivo/)).toBeVisible()
  expect(screen.getByRole('button', { name: 'Salvar' })).toBeDisabled()

  await usuario.click(screen.getByRole('button', { name: 'Remover imagem' }))
  expect(await screen.findByText('Imagem removida.')).toBeVisible()
  expect(botao.querySelector('img')).toBeNull()
})
