import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useLocation } from 'react-router'
import { z } from 'zod'
import { Botao } from '@/componentes/Botao'
import { Campo, MensagemDeErro } from '@/componentes/Campo'
import { useGoogle } from './Google'
import { useRecaptcha } from './Recaptcha'
import { useEntrar, useOpcoesDeAcesso, useSessao } from './sessao'
import { ESTILO_DO_LINK, TelaDeAcesso } from './TelaDeAcesso'

const esquema = z.object({
  nome_usuario: z.string().trim().min(1, 'Informe o usuário.'),
  senha: z.string().min(1, 'Informe a senha.'),
})

export function PaginaDeLogin() {
  const { data: usuario } = useSessao()
  const entrar = useEntrar()
  const opcoes = useOpcoesDeAcesso()
  const recaptcha = useRecaptcha(opcoes.data?.recaptcha_chave)
  const google = useGoogle(opcoes.data?.google_cliente_id)
  const destino = useLocation().state as { de?: string } | null
  const { register, handleSubmit, formState } = useForm({
    resolver: zodResolver(esquema),
    defaultValues: { nome_usuario: '', senha: '' },
  })

  if (usuario) return <Navigate to={destino?.de ?? '/'} replace />
  if (google.ligacao) return google.ligacao

  return (
    <TelaDeAcesso
      titulo="Entrar"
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
        rotulo="Usuário"
        autoComplete="username"
        autoCapitalize="none"
        erro={formState.errors.nome_usuario?.message}
        {...register('nome_usuario')}
      />
      <Campo
        rotulo="Senha"
        type="password"
        autoComplete="current-password"
        erro={formState.errors.senha?.message}
        {...register('senha')}
      />
      {opcoes.data?.recuperacao && (
        <Link to="/esqueci-a-senha" className={`justify-self-start ${ESTILO_DO_LINK}`}>
          Esqueci a senha
        </Link>
      )}
      {recaptcha.caixa}
      <MensagemDeErro>{entrar.error?.message ?? opcoes.error?.message}</MensagemDeErro>
      <Botao type="submit" ocupado={entrar.isPending || opcoes.isPending}>
        Entrar
      </Botao>
      {google.botao}
      {opcoes.data?.cadastro && (
        <p>
          Ainda não tem conta?{' '}
          <Link to="/cadastro" className={ESTILO_DO_LINK}>
            Criar nova conta
          </Link>
        </p>
      )}
      <div className="mt-2 grid gap-2 border-linha border-t pt-5">
        <p className="text-suave">Só quer conhecer o sistema? Entre sem senha, para consulta.</p>
        <Botao
          variante="secundario"
          ocupado={entrar.isPending}
          onClick={() => entrar.mutate(undefined)}
        >
          Ver demonstração
        </Botao>
      </div>
    </TelaDeAcesso>
  )
}
