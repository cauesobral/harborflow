import { t } from 'i18next'
import { NavLink, Outlet } from 'react-router'
import { usePorto } from '@/app/porto'
import { Pagina } from '@/componentes/Pagina'

const SECOES = ['usuarios', 'limites', 'acessos'] as const

export function Administracao() {
  const contexto = usePorto()
  return (
    <Pagina titulo={t('menu.administracao')}>
      <nav
        aria-label={t('menu.administracao')}
        className="mb-7 flex flex-wrap gap-x-6 border-linha border-b"
      >
        {SECOES.map((caminho) => (
          <NavLink
            key={caminho}
            to={caminho}
            className="-mb-px border-transparent border-b-3 py-2.5 font-medium aria-[current=page]:border-laranja"
          >
            {t(`administracao.secoes.${caminho}`)}
          </NavLink>
        ))}
      </nav>
      <Outlet context={contexto} />
    </Pagina>
  )
}
