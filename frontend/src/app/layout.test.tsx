import { screen } from '@testing-library/react'
import { expect, test } from 'vitest'
import { abrir } from '@/testes/abrir'

test('o menu do celular abre pelo botão e fecha ao escolher uma tela', async () => {
  const usuario = abrir('/portos/santos/painel')
  const menu = await screen.findByRole('button', { name: 'Menu' })
  await usuario.click(menu)
  expect(menu).toHaveAttribute('aria-expanded', 'true')

  await usuario.click(screen.getByRole('link', { name: 'Navios' }))
  expect(await screen.findByRole('heading', { name: 'Navios' })).toBeVisible()
  expect(menu).toHaveAttribute('aria-expanded', 'false')
})

test('no celular, a linha da tabela abre para mostrar o resto', async () => {
  const usuario = abrir('/portos/santos/navios')
  const detalhes = await screen.findByRole('button', { name: 'Detalhes: Aurora' })
  expect(detalhes).toHaveAttribute('aria-expanded', 'false')
  await usuario.click(detalhes)
  expect(detalhes).toHaveAttribute('aria-expanded', 'true')
})
