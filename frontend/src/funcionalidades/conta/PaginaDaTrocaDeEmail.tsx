import { t } from 'i18next'
import { Trans } from 'react-i18next'
import { Link, Navigate, useLocation, useNavigate } from 'react-router'
import type { Conta } from '@/api/cliente'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { MensagemDeErro } from '@/componentes/Campo'
import { Consulta } from '@/componentes/Estados'
import { useSessao } from '@/funcionalidades/sessao/sessao'
import { ESTILO_DO_LINK, TelaDeAcesso } from '@/funcionalidades/sessao/TelaDeAcesso'
import { useConfirmarTrocaDeEmail } from './consultas'

/**
 * Aberta pelo link da troca de e-mail, que traz o código depois do `#`. O link só vale na conta
 * que o pediu, então quem não está conectado entra antes e volta para cá.
 */
export function PaginaDaTrocaDeEmail() {
  const sessao = useSessao()
  const { pathname, hash } = useLocation()
  const token = hash.slice(1)

  if (!token) return <Navigate to="/" replace />
  return (
    <Consulta consulta={sessao}>
      {(conta) =>
        conta ? (
          <Confirmar conta={conta} token={token} />
        ) : (
          <Navigate to="/login" replace state={{ de: pathname + hash }} />
        )
      }
    </Consulta>
  )
}

function Confirmar({ conta, token }: { conta: Conta; token: string }) {
  const confirmar = useConfirmarTrocaDeEmail()
  const avisar = useAvisar()
  const navegar = useNavigate()

  return (
    <TelaDeAcesso
      titulo={t('conta.confirmarEmail')}
      aoEnviar={(evento) => {
        evento.preventDefault()
        confirmar.mutate(token, {
          onSuccess: () => {
            avisar(t('conta.emailTrocado'))
            void navegar('/', { replace: true })
          },
        })
      }}
    >
      <p>
        <Trans
          i18nKey="conta.confirmarNaConta"
          values={{ nome: conta.nome_usuario }}
          components={{ forte: <strong className="break-words" /> }}
        />
      </p>
      <MensagemDeErro>{confirmar.error?.message}</MensagemDeErro>
      <Botao type="submit" ocupado={confirmar.isPending}>
        {t('conta.confirmarEmail')}
      </Botao>
      <Link to="/" replace className={`justify-self-start ${ESTILO_DO_LINK}`}>
        {t('conta.agoraNao')}
      </Link>
    </TelaDeAcesso>
  )
}
