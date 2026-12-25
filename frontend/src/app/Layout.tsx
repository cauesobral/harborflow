import { t } from 'i18next'
import type { CSSProperties } from 'react'
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate, useParams } from 'react-router'
import type { Conta, Perfil, Porto } from '@/api/cliente'
import { Consulta } from '@/componentes/Estados'
import { MenuDaConta } from '@/funcionalidades/conta/MenuDaConta'
import { useImportacao } from '@/funcionalidades/importacao/consultas'
import { Sino } from '@/funcionalidades/notificacoes/Sino'
import { SeletorDeIdioma } from '@/idiomas/SeletorDeIdioma'
import { type ContextoDoPorto, usePortos } from './porto'

const PAGINAS = [
  { caminho: 'painel' },
  { caminho: 'movimentacao' },
  { caminho: 'plano' },
  { caminho: 'navios' },
  { caminho: 'politicas' },
  { caminho: 'historico' },
  { caminho: 'bercos', soAdministrador: true },
  { caminho: 'administracao', soAdministrador: true },
] as const satisfies { caminho: string; soAdministrador?: boolean }[]

function avisoDeConsulta(perfil: Perfil): string | undefined {
  if (perfil === 'VISITANTE' || perfil === 'CONSULTA') return t(`menu.avisos.${perfil}`)
}

export function Layout({ usuario }: { usuario: Conta }) {
  const { portoId } = useParams()
  const portos = usePortos()
  const aviso = avisoDeConsulta(usuario.perfil)

  return (
    <Consulta consulta={portos}>
      {(lista) => {
        const porto = lista.find((p) => p.id === portoId)
        if (!porto) return <Navigate to="/" replace />
        return (
          <>
            <Cabecalho porto={porto} portos={lista} usuario={usuario} />
            {aviso && (
              <aside
                aria-label={t('menu.soConsulta')}
                className="border-laranja border-y-2 px-5 py-2 text-center"
              >
                {aviso}
              </aside>
            )}
            <main key={porto.id}>
              <Outlet context={{ porto, usuario } satisfies ContextoDoPorto} />
            </main>
          </>
        )
      }}
    </Consulta>
  )
}

function Cabecalho({ porto, portos, usuario }: { porto: Porto; portos: Porto[]; usuario: Conta }) {
  const navegar = useNavigate()
  // Em qualquer página: abrir o site é o que mantém os navios anunciados em dia
  useImportacao(porto.id)
  const pagina = useLocation().pathname.split('/').slice(3).join('/')
  const administrador = usuario.perfil === 'ADMINISTRADOR'
  const paginas = PAGINAS.filter((p) => administrador || !('soAdministrador' in p))
  // Os links se espalham até este limite. Em telas médias ele encolhe, para que fiquem no meio:
  // 59rem é o que o porto, o sino, a conta e o idioma ocupam, contado dos dois lados
  const n = paginas.length
  const largura = {
    '--largura-do-menu': `clamp(${n * 6}rem, 100vw - 59rem, ${n * 7.5}rem)`,
  } as CSSProperties

  return (
    <header
      style={largura}
      className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-2.5 xl:grid xl:grid-cols-[1fr_minmax(auto,var(--largura-do-menu))_1fr]"
    >
      <Link to="painel" className="xl:justify-self-start">
        <img src="/logo.svg" alt={t('menu.irAoPainel')} className="h-12 max-w-none sm:h-16" />
      </Link>
      <nav
        aria-label={t('menu.principal')}
        className="order-last w-full overflow-x-auto p-1 xl:order-none xl:overflow-visible"
      >
        <div className="mx-auto flex max-w-(--largura-do-menu) justify-between gap-1">
          {paginas.map(({ caminho }) => (
            <NavLink
              key={caminho}
              to={caminho}
              className="whitespace-nowrap rounded-md px-3 py-2.5 font-medium md:max-2xl:px-2 hover:bg-creme aria-[current=page]:bg-creme aria-[current=page]:shadow-[inset_0_-3px_var(--color-laranja)]"
            >
              {t(`menu.${caminho}`)}
            </NavLink>
          ))}
        </div>
      </nav>
      <div className="ml-auto flex flex-wrap items-center justify-end gap-1 text-suave sm:gap-3 xl:flex-nowrap xl:max-2xl:gap-1.5">
        {portos.length > 1 ? (
          <select
            aria-label={t('geral.porto')}
            value={porto.id}
            onChange={(e) => navegar(`/portos/${e.target.value}/${pagina || 'painel'}`)}
            className="min-h-9 rounded-md border border-suave bg-white px-2 text-tinta"
          >
            {portos.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nome}
              </option>
            ))}
          </select>
        ) : (
          <span>{porto.nome}</span>
        )}
        <Sino porto={porto} usuario={usuario} />
        <MenuDaConta conta={usuario} />
        <SeletorDeIdioma lugar="cabecalho" />
      </div>
    </header>
  )
}
