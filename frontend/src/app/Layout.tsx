import { t } from 'i18next'
import type { CSSProperties } from 'react'
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate, useParams } from 'react-router'
import type { Conta, Perfil, Porto } from '@/api/cliente'
import { Consulta } from '@/componentes/Estados'
import { usePainelSuspenso } from '@/componentes/usePainelSuspenso'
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
                className="border-laranja border-y-2 px-5 py-1 text-center text-sm sm:py-2 sm:text-base"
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
  const { raiz, botao, aberto, setAberto } = usePainelSuspenso<HTMLElement>()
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
      className="flex items-center gap-x-1 px-3 py-2 md:flex-wrap md:gap-x-4 md:gap-y-2 md:px-5 md:py-2.5 xl:grid xl:grid-cols-[1fr_minmax(auto,var(--largura-do-menu))_1fr]"
    >
      <Link to="painel" className="shrink-0 xl:justify-self-start">
        <picture>
          <source media="(min-width: 48rem)" srcSet="/logo.svg" />
          <img src="/simbolo.svg" alt={t('menu.irAoPainel')} className="h-9 max-w-none md:h-16" />
        </picture>
      </Link>
      <nav
        ref={raiz}
        aria-label={t('menu.principal')}
        className="order-first md:order-last md:w-full md:overflow-x-auto md:p-1 xl:order-none xl:overflow-visible"
      >
        <button
          ref={botao}
          type="button"
          aria-label={t('menu.abrir')}
          aria-expanded={aberto}
          onClick={() => setAberto(!aberto)}
          className="grid size-11 place-items-center rounded-md hover:bg-creme md:hidden"
        >
          <svg
            aria-hidden="true"
            viewBox="0 0 22 18"
            className="w-5.5 fill-none stroke-2 stroke-current"
          >
            <path strokeLinecap="round" d="M2 2h18M2 9h18M2 16h18" />
          </svg>
        </button>
        <div
          className={`${aberto ? 'max-md:flex' : 'max-md:hidden'} mx-auto justify-between gap-1 max-md:fixed max-md:inset-x-3 max-md:z-20 max-md:mt-1 max-md:flex-col max-md:rounded-md max-md:border max-md:border-linha max-md:bg-white max-md:p-2 max-md:shadow-lg md:flex md:max-w-(--largura-do-menu)`}
        >
          {paginas.map(({ caminho }) => (
            <NavLink
              key={caminho}
              to={caminho}
              onClick={() => setAberto(false)}
              className="whitespace-nowrap rounded-md px-3 py-2.5 font-medium md:max-2xl:px-2 hover:bg-creme aria-[current=page]:bg-creme aria-[current=page]:shadow-[inset_0_-3px_var(--color-laranja)]"
            >
              {t(`menu.${caminho}`)}
            </NavLink>
          ))}
        </div>
      </nav>
      <div className="ms-auto flex items-center justify-end text-suave max-md:min-w-0 sm:gap-3 xl:max-2xl:gap-1.5">
        {portos.length > 1 ? (
          <select
            aria-label={t('geral.porto')}
            value={porto.id}
            onChange={(e) => navegar(`/portos/${e.target.value}/${pagina || 'painel'}`)}
            className="min-h-9 min-w-0 text-ellipsis rounded-md border border-suave bg-white px-1 text-sm text-tinta sm:px-2 sm:text-base"
          >
            {portos.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nome}
              </option>
            ))}
          </select>
        ) : (
          <span className="truncate">{porto.nome}</span>
        )}
        <Sino porto={porto} usuario={usuario} />
        <MenuDaConta conta={usuario} />
        <SeletorDeIdioma lugar="cabecalho" />
      </div>
    </header>
  )
}
