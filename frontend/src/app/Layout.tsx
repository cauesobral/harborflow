import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate, useParams } from 'react-router'
import type { Perfil, Porto, Usuario } from '@/api/cliente'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Consulta } from '@/componentes/Estados'
import { useImportacao } from '@/funcionalidades/importacao/consultas'
import { Sino } from '@/funcionalidades/relatorios/Sino'
import { useSair } from '@/funcionalidades/sessao/sessao'
import { type ContextoDoPorto, podePedirRelatorio, usePortos } from './porto'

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

export function Layout({ usuario }: { usuario: Usuario }) {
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

function Cabecalho({
  porto,
  portos,
  usuario,
}: {
  porto: Porto
  portos: Porto[]
  usuario: Usuario
}) {
  const navegar = useNavigate()
  const avisar = useAvisar()
  const sair = useSair()
  // Em qualquer página: abrir o site é o que mantém os navios anunciados em dia
  useImportacao(porto.id)
  const pagina = useLocation().pathname.split('/').slice(3).join('/')
  const administrador = usuario.perfil === 'ADMINISTRADOR'

  return (
    <header className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-6 gap-y-2 px-5 py-2.5">
      <Link to="painel">
        <img src="/logo.svg" alt="HarborFlow, ir ao painel" className="h-12 sm:h-16" />
      </Link>
      <nav
        aria-label="Principal"
        className="order-last flex w-full gap-1 overflow-x-auto p-1 lg:order-none lg:w-auto lg:flex-1"
      >
        {PAGINAS.filter((p) => administrador || !p.soAdministrador).map(({ caminho, nome }) => (
          <NavLink
            key={caminho}
            to={caminho}
            className="rounded-md px-3 py-2.5 font-medium hover:bg-creme aria-[current=page]:bg-creme aria-[current=page]:shadow-[inset_0_-3px_var(--color-laranja)]"
          >
            {nome}
          </NavLink>
        ))}
      </nav>
      <div className="ml-auto flex flex-wrap items-center justify-end gap-3 text-suave">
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
        {podePedirRelatorio(usuario) && <Sino visitante={usuario.perfil === 'VISITANTE'} />}
        <span>{usuario.nome_usuario}</span>
        <Botao
          variante="secundario"
          tamanho="pequeno"
          ocupado={sair.isPending}
          onClick={() => sair.mutate(undefined, { onError: (erro) => avisar(erro.message) })}
        >
          Sair
        </Botao>
      </div>
    </header>
  )
}
