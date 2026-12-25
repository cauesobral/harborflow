import { t } from 'i18next'
import { useTranslation } from 'react-i18next'
import { Navigate, Outlet, Route, Routes, useLocation } from 'react-router'
import { Consulta } from '@/componentes/Estados'
import { Acessos } from '@/funcionalidades/administracao/Acessos'
import { Administracao } from '@/funcionalidades/administracao/Administracao'
import { Limites } from '@/funcionalidades/administracao/Limites'
import { Usuarios } from '@/funcionalidades/administracao/Usuarios'
import { PaginaDeBercos } from '@/funcionalidades/bercos/PaginaDeBercos'
import { PaginaDaTrocaDeEmail } from '@/funcionalidades/conta/PaginaDaTrocaDeEmail'
import { PaginaDeConfiguracoes } from '@/funcionalidades/conta/PaginaDeConfiguracoes'
import { PaginaDeNavios } from '@/funcionalidades/escalas/PaginaDeNavios'
import { PaginaDeHistorico } from '@/funcionalidades/historico/PaginaDeHistorico'
import { PaginaDeMovimentacao } from '@/funcionalidades/movimentacao/PaginaDeMovimentacao'
import { PaginaDoPainel } from '@/funcionalidades/painel/PaginaDoPainel'
import { PaginaDoPlano } from '@/funcionalidades/plano/PaginaDoPlano'
import { PaginaDePoliticas } from '@/funcionalidades/politicas/PaginaDePoliticas'
import { PaginaDePrivacidade } from '@/funcionalidades/privacidade/PaginaDePrivacidade'
import { PaginaDeCadastro } from '@/funcionalidades/sessao/PaginaDeCadastro'
import { PaginaDeConfirmacao } from '@/funcionalidades/sessao/PaginaDeConfirmacao'
import { PaginaDeLogin } from '@/funcionalidades/sessao/PaginaDeLogin'
import { PaginaDeNovaSenha } from '@/funcionalidades/sessao/PaginaDeNovaSenha'
import { PaginaDeRecuperacao } from '@/funcionalidades/sessao/PaginaDeRecuperacao'
import { useSessao } from '@/funcionalidades/sessao/sessao'
import { PaginaDeSimulacao } from '@/funcionalidades/simulacao/PaginaDeSimulacao'
import { PaginaDeStatus } from '@/funcionalidades/status/PaginaDeStatus'
import { Layout } from './Layout'
import { usePorto, usePortos } from './porto'

export function App() {
  const { i18n } = useTranslation()

  return (
    // Trocar o idioma refaz as telas: assim, nenhum texto fica no idioma anterior
    <Routes key={i18n.language}>
      <Route path="/login" element={<PaginaDeLogin />} />
      <Route path="/cadastro" element={<PaginaDeCadastro />} />
      <Route path="/confirmar-cadastro" element={<PaginaDeConfirmacao />} />
      <Route path="/confirmar-email" element={<PaginaDaTrocaDeEmail />} />
      <Route path="/esqueci-a-senha" element={<PaginaDeRecuperacao />} />
      <Route path="/nova-senha" element={<PaginaDeNovaSenha />} />
      <Route path="/privacidade" element={<PaginaDePrivacidade />} />
      <Route path="/status" element={<PaginaDeStatus />} />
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
              <Route path="movimentacao" element={<PaginaDeMovimentacao />} />
              <Route path="plano" element={<PaginaDoPlano />} />
              <Route path="plano/simulacao" element={<PaginaDeSimulacao />} />
              <Route path="navios" element={<PaginaDeNavios />} />
              <Route path="politicas" element={<PaginaDePoliticas />} />
              <Route path="historico" element={<PaginaDeHistorico />} />
              <Route path="configuracoes" element={<PaginaDeConfiguracoes />} />
              <Route element={<SoAdministrador />}>
                <Route path="bercos" element={<PaginaDeBercos />} />
                <Route path="administracao" element={<Administracao />}>
                  <Route index element={<Navigate to="usuarios" replace />} />
                  <Route path="usuarios" element={<Usuarios />} />
                  <Route path="limites" element={<Limites />} />
                  <Route path="acessos" element={<Acessos />} />
                </Route>
              </Route>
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
          <p className="p-8">{t('erros.nenhumPorto')}</p>
        )
      }
    </Consulta>
  )
}

/** Só esconde as telas; quem protege os dados é a API. */
function SoAdministrador() {
  const contexto = usePorto()
  if (contexto.usuario.perfil !== 'ADMINISTRADOR') {
    return <Navigate to={`/portos/${contexto.porto.id}/painel`} replace />
  }
  return <Outlet context={contexto} />
}
