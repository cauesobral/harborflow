import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link, Navigate } from 'react-router'
import { z } from 'zod'
import { Botao } from '@/componentes/Botao'
import { Campo, MensagemDeErro } from '@/componentes/Campo'
import { Consulta } from '@/componentes/Estados'
import { email, nomeDeUsuario, novaSenha } from '@/componentes/validacao'
import { useGoogle } from './Google'
import { useRecaptcha } from './Recaptcha'
import { useCadastrar, useOpcoesDeAcesso, useSessao } from './sessao'
import { ESTILO_DO_LINK, TelaDeAcesso } from './TelaDeAcesso'

const esquema = z
  .object({ nome_usuario: nomeDeUsuario, email, senha: novaSenha, confirmacao: z.string() })
  .refine((dados) => dados.senha === dados.confirmacao, {
    path: ['confirmacao'],
    error: 'As senhas não são iguais.',
  })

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
      titulo="Criar nova conta"
      aoEnviar={handleSubmit(({ confirmacao: _, ...conta }) =>
        recaptcha.comResposta((resposta) =>
          cadastrar.mutate(
            { ...conta, recaptcha: resposta },
            { onError: () => recaptcha.renovar() },
          ),
        ),
      )}
    >
      <p className="text-suave">
        A conta começa só para consulta. Para operar um porto, um administrador precisa liberar.
      </p>
      <Campo
        rotulo="Nome de usuário"
        autoComplete="username"
        autoCapitalize="none"
        erro={errors.nome_usuario?.message}
        {...register('nome_usuario')}
      />
      <Campo
        rotulo="E-mail"
        type="email"
        autoComplete="email"
        dica="Usado para recuperar a senha."
        erro={errors.email?.message}
        {...register('email')}
      />
      <Campo
        rotulo="Senha"
        type="password"
        autoComplete="new-password"
        dica="Ao menos 8 caracteres."
        erro={errors.senha?.message}
        {...register('senha')}
      />
      <Campo
        rotulo="Repita a senha"
        type="password"
        autoComplete="new-password"
        erro={errors.confirmacao?.message}
        {...register('confirmacao')}
      />
      {recaptcha.caixa}
      <MensagemDeErro>{cadastrar.error?.message}</MensagemDeErro>
      <Botao type="submit" ocupado={cadastrar.isPending}>
        Criar conta
      </Botao>
      {google.botao}
      <p>
        Já tem conta?{' '}
        <Link to="/login" className={ESTILO_DO_LINK}>
          Entrar
        </Link>
      </p>
    </TelaDeAcesso>
  )
}
