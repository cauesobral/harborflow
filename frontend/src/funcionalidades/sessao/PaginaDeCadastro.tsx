import { zodResolver } from '@hookform/resolvers/zod'
import { t } from 'i18next'
import { useForm } from 'react-hook-form'
import { Trans } from 'react-i18next'
import { Link, Navigate } from 'react-router'
import { z } from 'zod'
import { Botao } from '@/componentes/Botao'
import { Campo, MensagemDeErro } from '@/componentes/Campo'
import { Consulta } from '@/componentes/Estados'
import { email } from '@/componentes/validacao'
import { useGoogle } from './Google'
import { useRecaptcha } from './Recaptcha'
import { useOpcoesDeAcesso, usePedirCadastro, useSessao } from './sessao'
import { ESTILO_DO_LINK, TelaDeAcesso } from './TelaDeAcesso'

const esquema = z.object({ email })

export function PaginaDeCadastro() {
  const { data: usuario } = useSessao()
  const opcoes = useOpcoesDeAcesso()
  // O visitante pode passar da demonstração para uma conta própria
  if (usuario && usuario.perfil !== 'VISITANTE') return <Navigate to="/" replace />
  return (
    <Consulta consulta={opcoes}>
      {({ cadastro, recaptcha_chave, google_cliente_id }) =>
        cadastro ? (
          <Formulario chave={recaptcha_chave} clienteId={google_cliente_id} />
        ) : (
          <Navigate to="/login" replace />
        )
      }
    </Consulta>
  )
}

function Formulario({ chave, clienteId }: { chave: string | null; clienteId: string | null }) {
  const pedir = usePedirCadastro()
  const recaptcha = useRecaptcha(chave)
  const { register, handleSubmit, formState } = useForm({
    resolver: zodResolver(esquema),
    defaultValues: { email: '' },
  })
  const google = useGoogle(clienteId)

  if (google.ligacao) return google.ligacao
  if (pedir.isSuccess) {
    return (
      <TelaDeAcesso titulo={t('acesso.confiraEmail')}>
        <p role="status">
          <Trans
            i18nKey="acesso.confirmacaoEnviada"
            values={{ email: pedir.variables.email }}
            components={{ forte: <strong className="break-words" /> }}
          />
        </p>
        <p className="text-suave">{t('acesso.vejaSpam')}</p>
        <Link to="/login" className={`justify-self-start ${ESTILO_DO_LINK}`}>
          {t('acesso.voltarAoLogin')}
        </Link>
      </TelaDeAcesso>
    )
  }
  return (
    <TelaDeAcesso
      titulo={t('acesso.criarNova')}
      aoEnviar={handleSubmit((dados) =>
        recaptcha.comResposta((resposta) =>
          pedir.mutate({ ...dados, recaptcha: resposta }, { onError: () => recaptcha.renovar() }),
        ),
      )}
    >
      <p className="text-suave">{t('acesso.comecaPeloEmail')}</p>
      <Campo
        rotulo={t('conta.email')}
        type="email"
        autoComplete="email"
        erro={formState.errors.email?.message}
        {...register('email')}
      />
      {recaptcha.caixa}
      <MensagemDeErro>{pedir.error?.message}</MensagemDeErro>
      <Botao type="submit" ocupado={pedir.isPending}>
        {t('acesso.enviarLink')}
      </Botao>
      {google.botao}
      <p>
        {t('acesso.jaTemConta')}{' '}
        <Link to="/login" className={ESTILO_DO_LINK}>
          {t('acesso.entrar')}
        </Link>
      </p>
    </TelaDeAcesso>
  )
}
