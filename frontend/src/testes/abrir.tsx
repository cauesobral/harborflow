import { render } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { App } from '@/app/App'
import { Provedores } from '@/app/Provedores'

/** Abre o site inteiro em um endereço, com a API falsa de `servidor.ts`. */
export function abrir(endereco: string) {
  render(
    <MemoryRouter initialEntries={[endereco]}>
      <Provedores>
        <App />
      </Provedores>
    </MemoryRouter>,
  )
  return userEvent.setup()
}
