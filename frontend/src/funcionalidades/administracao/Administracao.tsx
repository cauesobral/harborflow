import { NavLink, Outlet } from 'react-router'
import { usePorto } from '@/app/porto'
import { Pagina } from '@/componentes/Pagina'

const SECOES = [
  { caminho: 'usuarios', nome: 'Usuários' },
  { caminho: 'limites', nome: 'Limites de alerta' },
  { caminho: 'acessos', nome: 'Acessos' },
]

export function Administracao() {
  const contexto = usePorto()
  return (
    <Pagina titulo="Administração">
      <nav aria-label="Administração" className="mb-7 flex flex-wrap gap-x-6 border-linha border-b">
        {SECOES.map(({ caminho, nome }) => (
          <NavLink
            key={caminho}
            to={caminho}
            className="-mb-px border-transparent border-b-3 py-2.5 font-medium aria-[current=page]:border-laranja"
          >
            {nome}
          </NavLink>
        ))}
      </nav>
      <Outlet context={contexto} />
    </Pagina>
  )
}
