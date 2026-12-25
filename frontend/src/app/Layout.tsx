import type { CSSProperties } from 'react'
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate, useParams } from 'react-router'
import type { Conta, Perfil, Porto } from '@/api/cliente'
import { Consulta } from '@/componentes/Estados'
import { MenuDaConta } from '@/funcionalidades/conta/MenuDaConta'
import { useImportacao } from '@/funcionalidades/importacao/consultas'
import { Sino } from '@/funcionalidades/notificacoes/Sino'
import { type ContextoDoPorto, usePortos } from './porto'

const PAGINAS: { caminho: string; nome: string; soAdministrador?: boolean }[] = [
  { caminho: 'painel', nome: 'Painel' },
  { caminho: 'movimentacao', nome: 'Movimentação' },
  { caminho: 'plano', nome: 'Plano' },
  { caminho: 'navios', nome: 'Navios' },
  { caminho: 'politicas', nome: 'Políticas' },
  { caminho: 'historico', nome: 'Histórico' },
  { caminho: 'bercos', nome: 'Berços', soAdministrador: true },
  { caminho: 'administracao', nome: 'Administração', soAdministrador: true },
]

const AVISOS_DE_CONSULTA: Partial<Record<Perfil, string>> = {
  VISITANTE: 'Esta é uma demonstração: você pode ver tudo, mas não alterar.',
  CONSULTA:
    'Sua conta é só para consulta. Para operar um porto, peça a um administrador o perfil de operador.',
}

export function Layout({ usuario }: { usuario: Conta }) {
  const { portoId } = useParams()
  const portos = usePortos()
  const aviso = AVISOS_DE_CONSULTA[usuario.perfil]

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
                aria-label="Só consulta"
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
  const paginas = PAGINAS.filter((p) => administrador || !p.soAdministrador)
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
        <img src="/logo.svg" alt="HarborFlow, ir ao painel" className="h-12 max-w-none sm:h-16" />
      </Link>
      <nav
        aria-label="Principal"
        className="order-last w-full overflow-x-auto p-1 xl:order-none xl:overflow-visible"
      >
        <div className="mx-auto flex max-w-(--largura-do-menu) justify-between gap-1">
          {paginas.map(({ caminho, nome }) => (
            <NavLink
              key={caminho}
              to={caminho}
              className="rounded-md px-3 py-2.5 font-medium md:max-2xl:px-2 hover:bg-creme aria-[current=page]:bg-creme aria-[current=page]:shadow-[inset_0_-3px_var(--color-laranja)]"
            >
              {nome}
            </NavLink>
          ))}
        </div>
      </nav>
      <div className="ml-auto flex flex-wrap items-center justify-end gap-1 text-suave sm:gap-3 xl:flex-nowrap xl:max-2xl:gap-1.5">
        {portos.length > 1 ? (
          <select
            aria-label="Porto"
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
      </div>
    </header>
  )
}
