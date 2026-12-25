import { screen, within } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'
import type { components } from '@/api/tipos.gerados'
import { abrir } from '@/testes/abrir'
import { API, servidor } from '@/testes/servidor'

type Situacao = components['schemas']['SituacaoSaida']

const situacao: Situacao = {
  estado: 'OPERANDO',
  verificada_em: '2026-12-24T12:00:00Z',
  componentes: [
    { componente: 'BANCO', estado: 'OPERANDO', atualizado_em: null },
    { componente: 'PREVISAO', estado: 'OPERANDO', atualizado_em: '2026-12-24T11:30:00Z' },
    { componente: 'NAVIOS_ANUNCIADOS', estado: 'OPERANDO', atualizado_em: null },
    { componente: 'RELATORIOS', estado: 'DESLIGADO', atualizado_em: null },
  ],
}

const responder = (corpo: Situacao) =>
  servidor.use(http.get(`${API}/situacao`, () => HttpResponse.json(corpo)))

const parte = (nome: string) => {
  const item = screen.getByRole('heading', { name: nome }).closest('li')
  if (!item) throw new Error(`${nome} não está na lista`)
  return within(item)
}

test('abre sem sessão, pelo link do login', async () => {
  servidor.use(http.get(`${API}/sessao`, () => HttpResponse.json({ detail: '' }, { status: 401 })))
  responder(situacao)
  const pessoa = abrir('/login')

  await pessoa.click(await screen.findByRole('link', { name: 'Status do site' }))

  expect(await screen.findByRole('heading', { name: 'Tudo funcionando' })).toBeVisible()
  expect(parte('Banco de dados').getByText('Funcionando')).toBeVisible()
  expect(parte('Clima e maré').getByText(/^Dados de /)).toBeVisible()
  expect(parte('Relatórios').getByText('Desligado')).toBeVisible()
})

test('mostra qual parte está com problema', async () => {
  responder({
    ...situacao,
    estado: 'INSTAVEL',
    componentes: situacao.componentes.map((c) =>
      c.componente === 'PREVISAO' ? { ...c, estado: 'FORA_DO_AR' } : c,
    ),
  })
  abrir('/status')

  expect(await screen.findByRole('heading', { name: 'Funcionando com limitações' })).toBeVisible()
  expect(parte('Clima e maré').getByText('Fora do ar')).toBeVisible()
  expect(parte('Banco de dados').getByText('Funcionando')).toBeVisible()
})

test('sem resposta da API, diz que está fora do ar e permite tentar de novo', async () => {
  servidor.use(http.get(`${API}/situacao`, () => new HttpResponse(null, { status: 404 })))
  const pessoa = abrir('/status')

  expect(await screen.findByRole('heading', { name: 'Fora do ar' })).toBeVisible()
  expect(screen.queryByRole('heading', { name: 'Partes do sistema' })).toBeNull()

  responder(situacao)
  await pessoa.click(screen.getByRole('button', { name: 'Tentar de novo' }))
  expect(await screen.findByRole('heading', { name: 'Tudo funcionando' })).toBeVisible()
})
