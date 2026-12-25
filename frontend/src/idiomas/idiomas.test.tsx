import { screen } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { afterEach, expect, test } from 'vitest'
import { dia, diferenca, horas, momento, volume } from '@/componentes/formatos'
import { abrir } from '@/testes/abrir'
import { API, servidor } from '@/testes/servidor'
import { retomarIdioma, usarIdioma } from '.'
import ingles from './en.json'
import portugues from './pt-BR.json'
import chines from './zh-CN.json'

afterEach(() => usarIdioma('pt-BR'))

type Textos = { [chave: string]: string | Textos }

const planos = (textos: Textos, inicio = ''): [string, string][] =>
  Object.entries(textos).flatMap(([chave, valor]) =>
    typeof valor === 'string'
      ? [[inicio + chave, valor] as [string, string]]
      : planos(valor, `${inicio}${chave}.`),
  )
/** O que a tradução não pode perder: os valores e as marcas de negrito e de links. */
const marcas = (texto: string) => (texto.match(/\{\{\w+\}\}|<\/?\w+>/g) ?? []).sort()

test.each([
  ['inglês', ingles, ''],
  // O chinês não distingue singular e plural
  ['chinês', chines, '_one'],
] as const)('%s tem os mesmos labels do português', (_, traduzidos, ausentes) => {
  const originais = planos(portugues).filter(([chave]) => !ausentes || !chave.endsWith(ausentes))
  const traducao = new Map(planos(traduzidos))
  expect([...traducao.keys()].sort()).toEqual(originais.map(([chave]) => chave).sort())
  for (const [chave, original] of originais) {
    const texto = traducao.get(chave) ?? ''
    expect(texto, chave).not.toBe('')
    expect(marcas(texto), chave).toEqual(marcas(original))
  }
})

test('trocar o idioma muda a tela, a página e os pedidos à API, e vale na próxima visita', async () => {
  const pedidos: (string | null)[] = []
  servidor.use(
    http.post(`${API}/sessao`, ({ request }) => {
      pedidos.push(request.headers.get('Accept-Language'))
      return HttpResponse.json({ detail: 'Incorrect username or password.' }, { status: 401 })
    }),
    http.get(`${API}/sessao`, () => HttpResponse.json({ detail: '' }, { status: 401 })),
  )
  const usuario = abrir('/login')
  await usuario.click(await screen.findByRole('button', { name: 'Idioma: Português' }))
  await usuario.click(screen.getByRole('button', { name: 'English' }))

  expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeVisible()
  expect(screen.getByRole('button', { name: 'Language: English' })).toHaveFocus()
  expect(document.documentElement.lang).toBe('en')
  expect(document.title).toBe('Sign in | HarborFlow')

  await usuario.click(screen.getByRole('button', { name: 'Sign in' }))
  expect(await screen.findByText('Enter the username.')).toBeVisible()
  await usuario.type(screen.getByLabelText('Username'), 'marina')
  await usuario.type(screen.getByLabelText('Password'), 'errada')
  await usuario.click(screen.getByRole('button', { name: 'Sign in' }))
  expect(await screen.findByText('Incorrect username or password.')).toBeVisible()
  expect(pedidos).toEqual(['en'])

  await usarIdioma('pt-BR')
  await retomarIdioma()
  expect(document.documentElement.lang).toBe('en')
})

test('no cabeçalho, os nomes próprios ficam como são', async () => {
  const usuario = abrir('/portos/santos/painel')
  await usuario.click(await screen.findByRole('button', { name: 'Idioma: Português' }))
  await usuario.click(screen.getByRole('button', { name: '中文' }))

  expect(await screen.findByRole('link', { name: '船舶动态' })).toBeVisible()
  expect(screen.getByRole('heading', { name: 'Aurora' })).toBeVisible()
  expect(screen.getByText('Porto de Santos')).toBeVisible()
  expect(screen.getByText('B1')).toBeVisible()
})

test('datas, números e unidades seguem o idioma', async () => {
  const exemplos = () => [
    dia('2026-12-24'),
    volume(4000, 'CONTEINERES', true),
    horas(0.5),
    diferenca(1.5),
    momento('2026-12-24T12:00:00Z').slice(0, 10),
  ]
  expect(exemplos()).toEqual([
    '24/12/2026',
    '4.000 unidades (estimado)',
    'menos de 1 h',
    '+1,5 h',
    '24/12/2026',
  ])
  await usarIdioma('en')
  expect(exemplos()).toEqual([
    '24/12/2026',
    '4,000 units (estimated)',
    'less than 1 h',
    '+1.5 h',
    '24/12/2026',
  ])
  await usarIdioma('zh-CN')
  expect(exemplos()).toEqual([
    '2026/12/24',
    '4,000 箱（估算）',
    '不到 1 小时',
    '+1.5 小时',
    '2026/12/24',
  ])
})

test('um idioma guardado que não existe mais é ignorado', async () => {
  localStorage.setItem('idioma', 'xx')
  await retomarIdioma()
  expect(document.documentElement.lang).toBe('pt-BR')
})
