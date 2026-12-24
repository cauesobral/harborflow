import { Navigate, Route, Routes, useLocation } from 'react-router'
import { Consulta } from '@/componentes/Estados'
import { PaginaDeNavios } from '@/funcionalidades/escalas/PaginaDeNavios'
import { PaginaDeHistorico } from '@/funcionalidades/historico/PaginaDeHistorico'
import { PaginaDoPainel } from '@/funcionalidades/painel/PaginaDoPainel'
import { PaginaDePoliticas } from '@/funcionalidades/politicas/PaginaDePoliticas'
import { PaginaDeLogin } from '@/funcionalidades/sessao/PaginaDeLogin'
import { useSessao } from '@/funcionalidades/sessao/sessao'
import { Layout } from './Layout'
import { usePortos } from './porto'

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<PaginaDeLogin />} />
      <Route path="*" element={<AreaRestrita />} />
    </Routes>
  )
}

function AreaRestrita() {
  const sessao = useSessao()
  const { pathname } = useLocation()
  return (
    <Consulta consulta={sessao}>
      {(usuario) =>
        usuario ? (
          <Routes>
            <Route path="/portos/:portoId" element={<Layout usuario={usuario} />}>
              <Route path="painel" element={<PaginaDoPainel />} />
              <Route path="navios" element={<PaginaDeNavios />} />
              <Route path="politicas" element={<PaginaDePoliticas />} />
              <Route path="historico" element={<PaginaDeHistorico />} />
              <Route path="*" element={<Navigate to="../painel" replace />} />
              <Route index element={<Navigate to="painel" replace />} />
            </Route>
            <Route path="*" element={<PrimeiroPorto />} />
          </Routes>
        ) : (
          <Navigate to="/login" replace state={{ de: pathname }} />
        )
      }
    </Consulta>
  )
}

/** O operador só recebe o próprio porto; o administrador começa pelo primeiro da lista. */
function PrimeiroPorto() {
  const portos = usePortos()
  return (
    <Consulta consulta={portos}>
      {([porto]) =>
        porto ? (
          <Navigate to={`/portos/${porto.id}/painel`} replace />
        ) : (
          <p className="p-8">Nenhum porto cadastrado.</p>
        )
      }
    </Consulta>
  )
}
