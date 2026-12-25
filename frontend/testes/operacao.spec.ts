import AxeBuilder from '@axe-core/playwright'
import { expect, type Page, test } from '@playwright/test'

const ADMIN = { nome: 'admin', senha: 'senha-so-dos-testes' }
const OPERADORA = { nome: 'joana', senha: 'outra-senha-de-teste' }

/** No lugar do script do Google: uma caixa comum que devolve a resposta aceita pela API de teste. */
const RECAPTCHA_FALSO = `
  window.grecaptcha = {
    ready: (pronto) => pronto(),
    render: (elemento, opcoes) => {
      const caixa = Object.assign(document.createElement('input'), { type: 'checkbox' })
      caixa.onchange = () => opcoes.callback('humano')
      const rotulo = document.createElement('label')
      rotulo.append(caixa, ' Não sou um robô')
      elemento.append(rotulo)
      return 0
    },
  }`

/** No lugar da página do Google: a API de teste aceita o próprio e-mail como credencial. */
let contaDoGoogle: string

let bloqueados: string[]

test.beforeEach(async ({ page }) => {
  bloqueados = []
  page.on('console', (mensagem) => {
    if (mensagem.text().includes('Content Security Policy')) bloqueados.push(mensagem.text())
  })
  await page.route('https://www.google.com/recaptcha/**', (rota) =>
    rota.fulfill({ contentType: 'text/javascript', body: RECAPTCHA_FALSO }),
  )
  await page.route('https://accounts.google.com/o/oauth2/**', (rota) => {
    const pedido = new URL(rota.request().url()).searchParams
    const retorno = new URLSearchParams({
      state: pedido.get('state') ?? '',
      id_token: contaDoGoogle,
    })
    return rota.fulfill({
      status: 302,
      headers: { location: `${pedido.get('redirect_uri')}#${retorno}` },
    })
  })
})

test.afterEach(() => {
  expect(bloqueados, 'a política de segurança bloqueou algo que o site usa').toEqual([])
})

async function entrar(page: Page, { nome, senha }: typeof ADMIN) {
  await page.getByLabel('Usuário').fill(nome)
  await page.getByLabel('Senha').fill(senha)
  await page.getByLabel('Não sou um robô').check()
  await page.getByRole('button', { name: 'Entrar' }).click()
  await expect(page.getByRole('heading', { name: /Próxima atracação/ })).toBeVisible()
}

async function sair(page: Page) {
  await page.getByRole('button', { name: /^Conta de/ }).click()
  await page.getByRole('button', { name: 'Sair' }).click()
}

/** O código do último link que chegou ao e-mail, com o `#`. */
async function codigoRecebido(page: Page, email: string) {
  const texto = await (await page.request.get(`/api/v1/teste/emails/${email}`)).json()
  return /#\S+/.exec(texto)?.[0]
}

/** Pede o cadastro, abre o link que chegou por e-mail e escolhe o nome e a senha. */
async function criarConta(page: Page, { nome, senha }: typeof ADMIN) {
  const email = `${nome}@example.com`
  await page.getByLabel('E-mail').fill(email)
  await page.getByLabel('Não sou um robô').check()
  await page.getByRole('button', { name: 'Enviar link' }).click()
  await expect(page.getByRole('heading', { name: 'Confira seu e-mail' })).toBeVisible()
  await conferirAcessibilidade(page)

  await page.goto(`/confirmar-cadastro${await codigoRecebido(page, email)}`)
  await page.getByLabel('Nome de usuário').fill(nome)
  await page.getByLabel('Senha', { exact: true }).fill(senha)
  await page.getByLabel('Repita a senha').fill(senha)
  await page.getByRole('button', { name: 'Criar conta' }).click()
  await expect(page.getByText(/Sua conta é só para consulta/)).toBeVisible()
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
    await sair(page)
  })

  await test.step('a operadora atraca o navio sugerido', async () => {
    await entrar(page, OPERADORA)
    await expect(page.getByRole('link', { name: 'Administração' })).toBeHidden()
    await page.getByRole('button', { name: 'Atracar MSC Aurora' }).first().click()
    await page.getByRole('dialog').getByRole('button', { name: 'Atracar' }).click()
    await expect(page.getByText('MSC Aurora atracou no B1.')).toBeVisible()
    await expect(
      page.getByRole('heading', { name: 'Próxima atracação: NYK Argus no B2' }),
    ).toBeVisible()
  })

  await test.step('registra a operação e a saída, e a escala vai para o histórico', async () => {
    await page.getByRole('link', { name: 'Movimentação' }).click()
    for (const acao of [
      'Iniciar operação',
      'Parar operação',
      'Retomar operação',
      'Encerrar operação',
      'Registrar saída',
    ]) {
      await page.getByRole('button', { name: `${acao}: MSC Aurora` }).click()
      await page.getByRole('dialog').getByRole('button', { name: acao }).click()
      await expect(page.getByRole('dialog')).toBeHidden()
    }
    await page.getByRole('link', { name: 'Histórico' }).click()
    await page.getByRole('button', { name: 'Status Todos' }).click()
    await page.getByRole('checkbox', { name: 'Saiu' }).check()
    await expect(page.getByText('1 navio', { exact: true })).toBeVisible()
    await conferirAcessibilidade(page)
    await page.keyboard.press('Escape')
    await expect(
      page.getByRole('row', { name: /MSC Aurora.*Saiu.*B1.*Tipo de atracação/ }),
    ).toBeVisible()
    await page.getByRole('button', { name: 'Diário: MSC Aurora' }).click()
    await expect(page.getByRole('dialog').getByRole('listitem')).toHaveCount(6)
    await conferirAcessibilidade(page)
    await page.keyboard.press('Escape')
  })

  await test.step('vê os alertas do porto, que deixam de contar como novos', async () => {
    await page.getByRole('button', { name: /^Notificações, .+ novas?$/ }).click()
    await expect(page.getByRole('region', { name: 'Calado acima do limite' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Notificações', exact: true })).toBeVisible()
    await page.keyboard.press('Escape')
  })

  await test.step('pede um relatório e o baixa pelo sino', async () => {
    const hoje = new Date().toLocaleDateString('sv-SE', { timeZone: 'America/Sao_Paulo' })
    await page.getByRole('button', { name: 'Gerar relatório' }).click()
    await page.getByLabel('Primeiro dia').fill('2026-01-01')
    await page.getByLabel('Último dia').fill(hoje)
    await conferirAcessibilidade(page)
    await page.getByRole('button', { name: 'Gerar', exact: true }).click()
    await page.getByRole('button', { name: 'Notificações, 1 nova' }).click()
    await expect(page.getByRole('button', { name: 'Notificações', exact: true })).toBeVisible()
    await conferirAcessibilidade(page)
    const download = page.waitForEvent('download')
    await page.getByRole('link', { name: /Baixar planilha.*Porto de Santos/ }).click()
    expect((await download).suggestedFilename()).toBe(`navios-santos-2026-01-01-a-${hoje}.xlsx`)
  })
})

test('todas as telas passam na verificação de acessibilidade e cabem no celular', async ({
  page,
}) => {
  test.slow() // percorre todas as telas, e o GitHub Actions passa dos 30 s padrão
  for (const [caminho, titulo] of [
    ['cadastro', 'Criar nova conta'],
    ['esqueci-a-senha', 'Esqueci a senha'],
    ['nova-senha#codigo', 'Nova senha'],
    ['confirmar-cadastro#codigo', 'Criar nova conta'],
    ['privacidade', 'Política de Privacidade'],
    ['status', 'Status do HarborFlow'],
    ['login', 'Entrar'],
  ]) {
    await page.goto(`/${caminho}`)
    for (const width of [1280, 360]) {
      await page.setViewportSize({ width, height: 800 })
      await expect(page.getByRole('heading', { level: 1, name: titulo })).toBeVisible()
      if (!/^(nova-senha|confirmar-cadastro|privacidade|status)/.test(caminho ?? '')) {
        await expect(page.getByLabel('Não sou um robô')).toBeVisible()
      }
      await conferirAcessibilidade(page)
      const larguraDaPagina = await page.evaluate(() => document.documentElement.scrollWidth)
      expect(larguraDaPagina, caminho).toBeLessThanOrEqual(width)
    }
  }
  await entrar(page, ADMIN)

  for (const caminho of [
    'painel',
    'movimentacao',
    'plano',
    'plano/simulacao',
    'navios',
    'politicas',
    'historico',
    'configuracoes',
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

test('quem se cadastra só consulta até o administrador liberar a operação', async ({ page }) => {
  await page.goto('/login')
  await page.getByRole('link', { name: 'Criar nova conta' }).click()
  await criarConta(page, { nome: 'lucas', senha: 'senha-do-lucas' })
  expect((await page.request.post('/api/v1/portos/paranagua/escalas')).status()).toBe(403)
  await sair(page)

  await entrar(page, ADMIN)
  await page.getByRole('link', { name: 'Administração' }).click()
  await page.getByRole('button', { name: 'Editar lucas' }).click()
  await page.getByLabel('Perfil').selectOption('Operador')
  await page.getByRole('dialog').getByLabel('Porto').selectOption('Porto de Paranaguá')
  await page.getByRole('button', { name: 'Salvar' }).click()
  await expect(page.getByText('Usuário lucas atualizado.')).toBeVisible()
  await sair(page)

  await entrar(page, { nome: 'lucas', senha: 'senha-do-lucas' })
  await expect(page).toHaveURL(/portos\/paranagua/)
  await expect(page.getByText(/Sua conta é só para consulta/)).toBeHidden()
})

test('entra com o Google e liga a conta que já tem o mesmo e-mail', async ({ page }) => {
  const continuar = page.getByRole('link', { name: 'Continuar com o Google' })
  contaDoGoogle = 'rita@example.com'
  await page.goto('/login')
  await continuar.click()
  await expect(page.getByText(/Sua conta é só para consulta/)).toBeVisible()
  await sair(page)

  contaDoGoogle = 'admin@example.com'
  await page.goto('/login')
  await continuar.click()
  await expect(page.getByRole('heading', { name: 'Ligar ao Google' })).toBeVisible()
  await conferirAcessibilidade(page)
  await page.getByLabel('Senha').fill(ADMIN.senha)
  await page.getByRole('button', { name: 'Ligar e entrar' }).click()
  await expect(page.getByRole('link', { name: 'Administração' })).toBeVisible()
  await sair(page)

  await continuar.click()
  await expect(page.getByRole('link', { name: 'Administração' })).toBeVisible()
})

test('a pessoa muda a imagem, o nome e a senha e depois exclui a própria conta', async ({
  page,
}) => {
  const conta = { nome: 'bia', senha: 'senha-da-bia' }
  await page.goto('/')
  await page.getByRole('button', { name: 'Ver demonstração' }).click()
  await page.getByRole('button', { name: 'Conta de visitante' }).click()
  await conferirAcessibilidade(page)
  await page.getByRole('button', { name: 'Excluir minha conta' }).click()
  await expect(page.getByText(/Todos os visitantes usam esta mesma conta/)).toBeVisible()
  await conferirAcessibilidade(page)

  await page.getByRole('link', { name: 'Criar minha conta' }).click()
  await criarConta(page, conta)

  await test.step('envia uma imagem, que é reduzida antes', async () => {
    await page.getByRole('button', { name: 'Conta de bia' }).click()
    await page.getByRole('button', { name: 'Alterar imagem da conta' }).click()
    const janela = page.getByRole('dialog')
    await janela.getByLabel('Escolher imagem').setInputFiles('../docs/plano.png')
    await conferirAcessibilidade(page)
    await janela.getByRole('button', { name: 'Salvar' }).click()
    await expect(page.getByText('Imagem atualizada.')).toBeVisible()
    const foto = page.getByRole('button', { name: 'Conta de bia' }).locator('img')
    await expect.poll(() => foto.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBe(256)
    const bytes = await (await page.request.get('/api/v1/conta/foto')).body()
    expect(bytes.length).toBeLessThan(60_000)
  })

  await test.step('troca o nome e a senha', async () => {
    await page.getByRole('button', { name: 'Conta de bia' }).click()
    await page.getByRole('link', { name: 'Configurações' }).click()
    await page.getByLabel('Nome de usuário').fill('beatriz')
    await page.getByRole('button', { name: 'Salvar nome' }).click()
    await expect(page.getByRole('button', { name: 'Conta de beatriz' })).toBeVisible()
    await page.getByLabel('Senha atual').fill(conta.senha)
    await page.getByLabel('Nova senha', { exact: true }).fill('outra-senha-da-bia')
    await page.getByLabel('Repita a nova senha').fill('outra-senha-da-bia')
    await page.getByRole('button', { name: 'Trocar senha' }).click()
    await expect(page.getByText(/^Senha trocada/)).toBeVisible()
  })

  await test.step('troca o e-mail pelo link, depois de entrar de novo', async () => {
    await page.getByLabel('E-mail').fill('beatriz@example.com')
    await page.getByLabel('Senha, para trocar o e-mail').fill('outra-senha-da-bia')
    await conferirAcessibilidade(page)
    await page.getByRole('button', { name: 'Enviar link' }).click()
    await expect(page.getByText(/Enviamos um e-mail para beatriz@example.com/)).toBeVisible()
    await expect(page.getByLabel('E-mail')).toHaveValue('bia@example.com')
    await sair(page)

    await page.goto(`/confirmar-email${await codigoRecebido(page, 'beatriz@example.com')}`)
    await page.getByLabel('Usuário').fill('beatriz')
    await page.getByLabel('Senha').fill('outra-senha-da-bia')
    await page.getByLabel('Não sou um robô').check()
    await page.getByRole('button', { name: 'Entrar', exact: true }).click()
    await expect(page.getByText(/usar este e-mail na conta beatriz/)).toBeVisible()
    await conferirAcessibilidade(page)
    await page.getByRole('button', { name: 'Confirmar e-mail' }).click()
    await expect(page.getByText('E-mail da conta trocado.')).toBeVisible()
    await page.getByRole('button', { name: 'Conta de beatriz' }).click()
    await page.getByRole('link', { name: 'Configurações' }).click()
    await expect(page.getByLabel('E-mail')).toHaveValue('beatriz@example.com')
  })

  await test.step('exclui a conta, que não entra mais', async () => {
    await page.getByRole('button', { name: 'Excluir minha conta' }).click()
    await page.getByRole('dialog').getByLabel('Senha atual').fill('outra-senha-da-bia')
    await conferirAcessibilidade(page)
    await page.getByRole('button', { name: 'Excluir conta' }).click()
    await expect(page.getByText('Sua conta foi excluída.')).toBeVisible()
    await page.getByLabel('Usuário').fill('beatriz')
    await page.getByLabel('Senha').fill('outra-senha-da-bia')
    await page.getByLabel('Não sou um robô').check()
    await page.getByRole('button', { name: 'Entrar', exact: true }).click()
    await expect(page.getByText('Usuário ou senha incorretos.')).toBeVisible()
  })
})

test('o visitante conhece o sistema sem senha e sem alterar nada', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Ver demonstração' }).click()
  await expect(page.getByLabel('Porto', { exact: true })).toBeVisible()

  for (const caminho of ['painel', 'movimentacao', 'plano', 'navios', 'politicas', 'historico']) {
    await page.goto(`/portos/paranagua/${caminho}`)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await expect(page.getByText('Carregando…')).toHaveCount(0)
    await expect(
      page.getByRole('button', {
        name: /Atracar|Registrar|Iniciar|Encerrar|Parar|Mudar|Perdeu|Incluir|Editar/,
      }),
    ).toHaveCount(0)
    await conferirAcessibilidade(page)
  }
  const resposta = await page.request.post('/api/v1/portos/paranagua/escalas')
  expect(resposta.status()).toBe(403)

  await page.goto('/portos/paranagua/painel')
  await page.getByRole('button', { name: /^Notificações/ }).click()
  await expect(page.getByRole('heading', { name: /^Alertas do Porto de Paranaguá/ })).toBeVisible()
  await expect(page.getByText('Buscando…')).toBeHidden()
  await conferirAcessibilidade(page)

  await page.goto('/portos/paranagua/plano')
  await page.getByRole('link', { name: 'Simular atraso' }).click()
  await page.getByLabel('Atraso (h)').fill('48')
  await page.getByRole('button', { name: 'Preencher custo com um exemplo' }).click()
  await page.getByRole('button', { name: 'Simular' }).click()
  await expect(page.getByRole('heading', { level: 2 })).toBeVisible()
  await expect(page.getByLabel('Linha do tempo dos berços')).toBeVisible()
  await conferirAcessibilidade(page)

  await page.goto('/portos/paranagua/historico?de=2026-01-01&ate=2026-12-31')
  await page.getByRole('button', { name: 'Gerar relatório' }).click()
  await page.getByRole('button', { name: 'Gerar', exact: true }).click()
  await page.getByRole('button', { name: 'Notificações, 1 nova' }).click()
  await expect(page.getByRole('link', { name: /Baixar planilha.*Paranaguá/ })).toBeVisible()
})

test('o fundo do cais fica reto com textos de alturas diferentes', async ({ page }) => {
  await page.route('**/api/v1/portos/*/painel', async (rota) => {
    const resposta = await rota.fetch()
    const painel = await resposta.json()
    const [livre, ocupado, nomeLongo] = painel.bercos
    Object.assign(livre, { escala: null, ocupado_por: null })
    Object.assign(ocupado, { escala: null, ocupado_por: 'HAM 316' })
    Object.assign(nomeLongo, { identificador: 'Terminal de granéis líquidos da margem esquerda' })
    await rota.fulfill({ response: resposta, json: painel })
  })
  await page.goto('/')
  await page.getByRole('button', { name: 'Ver demonstração' }).click()

  const cais = page.getByRole('region', { name: 'Cais' })
  await expect(cais.getByText('sem carga a operar')).toBeVisible()
  await expect(cais.getByText('Terminal de granéis líquidos')).toBeVisible()
  const topos = await cais
    .locator('li svg')
    .evaluateAll((desenhos) => desenhos.map((d) => d.getBoundingClientRect().top))
  expect(topos.length).toBeGreaterThanOrEqual(3)
  expect(new Set(topos).size).toBe(1)
})
