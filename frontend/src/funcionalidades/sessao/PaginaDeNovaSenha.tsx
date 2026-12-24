import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useLocation, useNavigate } from 'react-router'
import { z } from 'zod'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Campo, MensagemDeErro } from '@/componentes/Campo'
import { novaSenha } from '@/componentes/validacao'
import { useDefinirNovaSenha } from './sessao'
import { ESTILO_DO_LINK, TelaDeAcesso } from './TelaDeAcesso'

const esquema = z
  .object({ senha: novaSenha, confirmacao: z.string() })
  .refine((dados) => dados.senha === dados.confirmacao, {
    path: ['confirmacao'],
    error: 'As senhas não são iguais.',
  })

/** Aberta pelo link do e-mail, que traz o código depois do `#`. */
export function PaginaDeNovaSenha() {
  const token = useLocation().hash.slice(1)
  const definir = useDefinirNovaSenha()
  const avisar = useAvisar()
  const navegar = useNavigate()
  const { register, handleSubmit, formState } = useForm({
    resolver: zodResolver(esquema),
    defaultValues: { senha: '', confirmacao: '' },
  })
  const { errors } = formState

  if (!token) return <Navigate to="/login" replace />

  return (
    <TelaDeAcesso
      titulo="Nova senha"
      aoEnviar={handleSubmit(({ senha }) =>
        definir.mutate(
          { token, senha },
          {
            onSuccess: () => {
              avisar('Senha trocada.')
              void navegar('/', { replace: true })
            },
          },
        ),
      )}
    >
      <Campo
        rotulo="Nova senha"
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
      <MensagemDeErro>{definir.error?.message}</MensagemDeErro>
      <Botao type="submit" ocupado={definir.isPending}>
        Trocar senha e entrar
      </Botao>
      {definir.isError && (
        <Link to="/esqueci-a-senha" className={`justify-self-start ${ESTILO_DO_LINK}`}>
          Pedir outro link
        </Link>
      )}
    </TelaDeAcesso>
  )
}
