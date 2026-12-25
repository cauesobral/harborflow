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
import { useRecaptcha } from './Recaptcha'
import { useOpcoesDeAcesso, usePedirRecuperacao } from './sessao'
import { ESTILO_DO_LINK, TelaDeAcesso } from './TelaDeAcesso'

const esquema = z.object({ email })

export function PaginaDeRecuperacao() {
  const opcoes = useOpcoesDeAcesso()
  return (
    <Consulta consulta={opcoes}>
      {({ recuperacao, recaptcha_chave }) =>
        recuperacao ? <Formulario chave={recaptcha_chave} /> : <Navigate to="/login" replace />
      }
    </Consulta>
  )
}

function Formulario({ chave }: { chave: string | null }) {
  const pedir = usePedirRecuperacao()
  const recaptcha = useRecaptcha(chave)
  const { register, handleSubmit, formState } = useForm({
    resolver: zodResolver(esquema),
    defaultValues: { email: '' },
  })
  const voltar = (
    <Link to="/login" className={`justify-self-start ${ESTILO_DO_LINK}`}>
      {t('acesso.voltarAoLogin')}
    </Link>
  )

  if (pedir.isSuccess) {
    return (
      <TelaDeAcesso titulo={t('acesso.confiraEmail')}>
        <p role="status">
          <Trans
            i18nKey="acesso.linkEnviado"
            values={{ email: pedir.variables.email }}
            components={{ forte: <strong className="break-words" /> }}
          />
        </p>
        <p className="text-suave">{t('acesso.naoChegou')}</p>
        {voltar}
      </TelaDeAcesso>
    )
  }
  return (
    <TelaDeAcesso
      titulo={t('acesso.esqueci')}
      aoEnviar={handleSubmit((dados) =>
        recaptcha.comResposta((resposta) =>
          pedir.mutate({ ...dados, recaptcha: resposta }, { onError: () => recaptcha.renovar() }),
        ),
      )}
    >
      <p className="text-suave">{t('acesso.informeEmail')}</p>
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
      {voltar}
    </TelaDeAcesso>
  )
}
