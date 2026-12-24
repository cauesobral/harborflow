import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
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
      Voltar ao login
    </Link>
  )

  if (pedir.isSuccess) {
    return (
      <TelaDeAcesso titulo="Confira seu e-mail">
        <p role="status">
          Se <strong className="break-words">{pedir.variables.email}</strong> tiver uma conta, você
          receberá um link para trocar a senha. Ele vale por 1 hora.
        </p>
        <p className="text-suave">
          Não chegou em alguns minutos? Veja a caixa de spam. Se a sua conta não tem e-mail
          cadastrado, peça a um administrador para trocar a senha.
        </p>
        {voltar}
      </TelaDeAcesso>
    )
  }
  return (
    <TelaDeAcesso
      titulo="Esqueci a senha"
      aoEnviar={handleSubmit((dados) =>
        recaptcha.comResposta((resposta) =>
          pedir.mutate({ ...dados, recaptcha: resposta }, { onError: () => recaptcha.renovar() }),
        ),
      )}
    >
      <p className="text-suave">
        Informe o e-mail da sua conta para receber um link e escolher outra senha.
      </p>
      <Campo
        rotulo="E-mail"
        type="email"
        autoComplete="email"
        erro={formState.errors.email?.message}
        {...register('email')}
      />
      {recaptcha.caixa}
      <MensagemDeErro>{pedir.error?.message}</MensagemDeErro>
      <Botao type="submit" ocupado={pedir.isPending}>
        Enviar link
      </Botao>
      {voltar}
    </TelaDeAcesso>
  )
}
