import { screen } from '@testing-library/react'
import { t } from 'i18next'
import { HttpResponse, http } from 'msw'
import { afterEach, expect, test } from 'vitest'
import { dia, diferenca, horas, momento, volume } from '@/componentes/formatos'
import { abrir } from '@/testes/abrir'
import { API, servidor } from '@/testes/servidor'
import { retomarIdioma, usarIdioma } from '.'
import arabe from './ar.json'
import ingles from './en.json'
import espanhol from './es.json'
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

/** As formas do plural que o português usa nos labels e as que a tradução precisa ter. */
const PLURAL = /_(zero|one|two|few|many|other)$/
const FORMAS = {
  en: ['one', 'other'],
  es: ['one', 'other'],
  'zh-CN': ['other'],
  ar: ['zero', 'one', 'two', 'few', 'many', 'other'],
}

function esperados(formas: string[]): Map<string, string> {
  const originais = new Map(planos(portugues))
  const plurais = [...originais.keys()]
    .filter((chave) => chave.endsWith('_other'))
    .map((chave) => chave.replace(PLURAL, ''))
  const labels = new Map(
    [...originais].filter(
      ([chave]) => !plurais.includes(chave.replace(PLURAL, '')) || chave.endsWith('_zero'),
    ),
  )
  for (const chave of plurais) {
    for (const forma of formas) {
      labels.set(`${chave}_${forma}`, originais.get(`${chave}_other`) ?? '')
    }
  }
  return labels
}

test.each([
  ['en', ingles],
  ['es', espanhol],
  ['zh-CN', chines],
  ['ar', arabe],
] as const)('%s tem os mesmos labels do português', (idioma, traduzidos) => {
  const originais = esperados(FORMAS[idioma])
  const traducao = new Map(planos(traduzidos))
  expect([...traducao.keys()].sort()).toEqual([...originais.keys()].sort())
  for (const [chave, original] of originais) {
    const texto = traducao.get(chave) ?? ''
    expect(texto, chave).not.toBe('')
    // "Nenhum", "um" e "dois" podem dispensar o número: em árabe, são a própria palavra
    if (/_(zero|one|two)$/.test(chave)) continue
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
  await usarIdioma('es')
  expect(exemplos()).toEqual([
    '24/12/26',
    '4000 unidades (estimado)',
    'menos de 1 h',
    '+1,5 h',
    '24/12/26, ',
  ])
  await usarIdioma('ar')
  // Sem as marcas invisíveis que o árabe põe para manter a ordem dos números
  expect(exemplos().map((texto) => texto.replace(/[\u200e\u200f\u2066\u2069]/g, ''))).toEqual([
    '24/12/2026',
    '4,000 وحدة (تقديري)',
    'أقل من ساعة',
    '+1.5 س',
    expect.stringContaining('24/12/'),
  ])
})

test('em árabe, a página se inverte e o plural tem seis formas', async () => {
  const usuario = abrir('/portos/santos/painel')
  await usuario.click(await screen.findByRole('button', { name: 'Idioma: Português' }))
  await usuario.click(screen.getByRole('button', { name: 'العربية' }))
  expect(await screen.findByRole('link', { name: 'السفن' })).toBeVisible()
  expect(document.documentElement).toHaveAttribute('dir', 'rtl')
  expect([0, 1, 2, 3, 11, 100].map((count) => t('fila.titulo', { count }))).toEqual([
    'لا توجد سفن في الانتظار',
    'سفينة واحدة في الانتظار',
    'سفينتان في الانتظار',
    '3 سفن في الانتظار',
    '11 سفينة في الانتظار',
    '100 سفينة في الانتظار',
  ])

  await usarIdioma('es')
  expect(document.documentElement).toHaveAttribute('dir', 'ltr')
})

test('um idioma guardado que não existe mais é ignorado', async () => {
  localStorage.setItem('idioma', 'xx')
  await retomarIdioma()
  expect(document.documentElement.lang).toBe('pt-BR')
})
