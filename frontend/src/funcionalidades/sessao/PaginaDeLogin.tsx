import { zodResolver } from '@hookform/resolvers/zod'
import { t } from 'i18next'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useLocation } from 'react-router'
import { z } from 'zod'
import { Botao } from '@/componentes/Botao'
import { Campo, MensagemDeErro } from '@/componentes/Campo'
import { erro, informeSenha } from '@/componentes/validacao'
import { useGoogle } from './Google'
import { useRecaptcha } from './Recaptcha'
import { useEntrar, useOpcoesDeAcesso, useSessao } from './sessao'
import { ESTILO_DO_LINK, TelaDeAcesso } from './TelaDeAcesso'

const esquema = z.object({
  nome_usuario: z.string().trim().min(1, erro('acesso.informeUsuario')),
  senha: informeSenha,
})

export function PaginaDeLogin() {
  const { data: usuario } = useSessao()
  const entrar = useEntrar()
  const opcoes = useOpcoesDeAcesso()
  const recaptcha = useRecaptcha(opcoes.data?.recaptcha_chave)
  const destino = useLocation().state as { de?: string } | null
  const google = useGoogle(opcoes.data?.google_cliente_id, destino?.de)
  const { register, handleSubmit, formState } = useForm({
    resolver: zodResolver(esquema),
    defaultValues: { nome_usuario: '', senha: '' },
  })

  if (usuario) return <Navigate to={destino?.de ?? '/'} replace />
  if (google.ligacao) return google.ligacao

  return (
    <TelaDeAcesso
      titulo={t('acesso.entrar')}
      aoEnviar={handleSubmit((credenciais) =>
        recaptcha.comResposta((resposta) =>
          entrar.mutate(
            { ...credenciais, recaptcha: resposta },
            { onError: () => recaptcha.renovar() },
          ),
        ),
      )}
    >
      <Campo
        rotulo={t('conta.nomeDeUsuarioCurto')}
        autoComplete="username"
        autoCapitalize="none"
        erro={formState.errors.nome_usuario?.message}
        {...register('nome_usuario')}
      />
      <Campo
        rotulo={t('conta.senha')}
        type="password"
        autoComplete="current-password"
        erro={formState.errors.senha?.message}
        {...register('senha')}
      />
      {opcoes.data?.recuperacao && (
        <Link to="/esqueci-a-senha" className={`justify-self-start ${ESTILO_DO_LINK}`}>
          {t('acesso.esqueci')}
        </Link>
      )}
      {recaptcha.caixa}
      <MensagemDeErro>{entrar.error?.message ?? opcoes.error?.message}</MensagemDeErro>
      <Botao type="submit" ocupado={entrar.isPending || opcoes.isPending}>
        {t('acesso.entrar')}
      </Botao>
      {google.botao}
      {opcoes.data?.cadastro && (
        <p>
          {t('acesso.semConta')}{' '}
          <Link to="/cadastro" className={ESTILO_DO_LINK}>
            {t('acesso.criarNova')}
          </Link>
        </p>
      )}
      <div className="mt-2 grid gap-2 border-linha border-t pt-5">
        <p className="text-suave">{t('acesso.soConhecer')}</p>
        <Botao
          variante="secundario"
          ocupado={entrar.isPending}
          onClick={() => entrar.mutate(undefined)}
        >
          {t('acesso.demonstracao')}
        </Botao>
      </div>
    </TelaDeAcesso>
  )
}
