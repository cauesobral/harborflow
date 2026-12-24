import AxeBuilder from '@axe-core/playwright'
import { expect, type Page, test } from '@playwright/test'

const ADMIN = { nome: 'admin', senha: 'senha-so-dos-testes' }
const OPERADORA = { nome: 'joana', senha: 'outra-senha-de-teste' }

async function entrar(page: Page, { nome, senha }: typeof ADMIN) {
  await page.getByLabel('Usuário').fill(nome)
  await page.getByLabel('Senha').fill(senha)
  await page.getByRole('button', { name: 'Entrar' }).click()
  await expect(page.getByRole('heading', { name: /Próxima atracação/ })).toBeVisible()
}

async function conferirAcessibilidade(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze()
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`)).toEqual([])
}

test('do cadastro da operadora até a operação no histórico', async ({ page }) => {
  await test.step('o administrador cria a operadora', async () => {
    await page.goto('/')
    await entrar(page, ADMIN)
    await page.getByRole('link', { name: 'Administração' }).click()
    await page.getByRole('button', { name: 'Criar usuário' }).click()
    const janela = page.getByRole('dialog')
    await janela.getByLabel('Nome de usuário').fill(OPERADORA.nome)
    await janela.getByLabel('Senha').fill(OPERADORA.senha)
    await janela.getByLabel('Porto').selectOption('Porto de Santos')
    await janela.getByRole('button', { name: 'Criar usuário' }).click()
    await expect(page.getByText('Usuário joana criado.')).toBeVisible()
    await page.getByRole('button', { name: 'Sair' }).click()
  })

  await test.step('a operadora atraca o navio sugerido', async () => {
    await entrar(page, OPERADORA)
    await expect(page.getByRole('link', { name: 'Administração' })).toBeHidden()
    await page.getByRole('button', { name: 'Atracar MSC Aurora' }).first().click()
    await expect(page.getByText('MSC Aurora atracou no B1.')).toBeVisible()
    await expect(
      page.getByRole('heading', { name: 'Próxima atracação: NYK Argus no B2' }),
    ).toBeVisible()
  })

  await test.step('libera o berço, e a operação vai para o histórico', async () => {
    await page.getByRole('button', { name: 'Liberar B1, MSC Aurora' }).click()
    await page.getByRole('dialog').getByRole('button', { name: 'Liberar' }).click()
    await expect(page.getByText('B1 liberado.')).toBeVisible()
    await page.getByRole('link', { name: 'Histórico' }).click()
    await expect(page.getByRole('row', { name: /MSC Aurora.*B1.*Ordem de chegada/ })).toBeVisible()
  })
})

test('todas as telas passam na verificação de acessibilidade e cabem no celular', async ({
  page,
}) => {
  await page.goto('/login')
  await conferirAcessibilidade(page)
  await entrar(page, ADMIN)

  for (const caminho of [
    'painel',
    'navios',
    'politicas',
    'historico',
    'bercos',
    'administracao/usuarios',
    'administracao/limites',
    'administracao/acessos',
  ]) {
    await page.goto(`/portos/santos/${caminho}`)
    for (const width of [1280, 360]) {
      await page.setViewportSize({ width, height: 800 })
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await expect(page.getByText('Carregando…')).toHaveCount(0)
      await conferirAcessibilidade(page)
      const larguraDaPagina = await page.evaluate(() => document.documentElement.scrollWidth)
      expect(larguraDaPagina, caminho).toBeLessThanOrEqual(width)
    }
  }

  await page.goto('/portos/santos/navios')
  await page.getByRole('button', { name: 'Incluir navio' }).click()
  await conferirAcessibilidade(page)
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toBeHidden()
})

test('o visitante conhece o sistema sem senha e sem alterar nada', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Ver demonstração' }).click()
  await expect(page.getByLabel('Porto', { exact: true })).toBeVisible()

  for (const caminho of ['painel', 'navios', 'politicas', 'historico']) {
    await page.goto(`/portos/rio/${caminho}`)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await expect(page.getByText('Carregando…')).toHaveCount(0)
    await expect(page.getByRole('button', { name: /Atracar|Liberar|Incluir|Editar/ })).toHaveCount(
      0,
    )
    await conferirAcessibilidade(page)
  }
  const resposta = await page.request.post('/api/v1/portos/rio/turnos')
  expect(resposta.status()).toBe(403)
})
