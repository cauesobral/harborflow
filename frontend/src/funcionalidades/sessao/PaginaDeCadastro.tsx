import { zodResolver } from '@hookform/resolvers/zod'
import { t } from 'i18next'
import { useForm } from 'react-hook-form'
import { Link, Navigate } from 'react-router'
import { z } from 'zod'
import { Botao } from '@/componentes/Botao'
import { Campo, MensagemDeErro } from '@/componentes/Campo'
import { Consulta } from '@/componentes/Estados'
import { email, nomeDeUsuario, novaSenha, senhasDiferentes } from '@/componentes/validacao'
import { useGoogle } from './Google'
import { useRecaptcha } from './Recaptcha'
import { useCadastrar, useOpcoesDeAcesso, useSessao } from './sessao'
import { ESTILO_DO_LINK, TelaDeAcesso } from './TelaDeAcesso'

const esquema = z
  .object({ nome_usuario: nomeDeUsuario, email, senha: novaSenha, confirmacao: z.string() })
  .refine((dados) => dados.senha === dados.confirmacao, senhasDiferentes)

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
  const cadastrar = useCadastrar()
  const recaptcha = useRecaptcha(chave)
  const { register, handleSubmit, formState } = useForm({
    resolver: zodResolver(esquema),
    defaultValues: { nome_usuario: '', email: '', senha: '', confirmacao: '' },
  })
  const google = useGoogle(clienteId)
  const { errors } = formState

  if (google.ligacao) return google.ligacao

  return (
    <TelaDeAcesso
      titulo={t('acesso.criarNova')}
      aoEnviar={handleSubmit(({ confirmacao: _, ...conta }) =>
        recaptcha.comResposta((resposta) =>
          cadastrar.mutate(
            { ...conta, recaptcha: resposta },
            { onError: () => recaptcha.renovar() },
          ),
        ),
      )}
    >
      <p className="text-suave">{t('acesso.comecaSoConsulta')}</p>
      <Campo
        rotulo={t('conta.nomeDeUsuario')}
        autoComplete="username"
        autoCapitalize="none"
        erro={errors.nome_usuario?.message}
        {...register('nome_usuario')}
      />
      <Campo
        rotulo={t('conta.email')}
        type="email"
        autoComplete="email"
        dica={t('conta.dicaDoEmail')}
        erro={errors.email?.message}
        {...register('email')}
      />
      <Campo
        rotulo={t('conta.senha')}
        type="password"
        autoComplete="new-password"
        dica={t('conta.dicaDaSenha')}
        erro={errors.senha?.message}
        {...register('senha')}
      />
      <Campo
        rotulo={t('acesso.repitaSenha')}
        type="password"
        autoComplete="new-password"
        erro={errors.confirmacao?.message}
        {...register('confirmacao')}
      />
      {recaptcha.caixa}
      <MensagemDeErro>{cadastrar.error?.message}</MensagemDeErro>
      <Botao type="submit" ocupado={cadastrar.isPending}>
        {t('acesso.criarConta')}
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
