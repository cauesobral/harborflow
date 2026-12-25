import { zodResolver } from '@hookform/resolvers/zod'
import { t } from 'i18next'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useLocation, useNavigate } from 'react-router'
import { z } from 'zod'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Campo, MensagemDeErro } from '@/componentes/Campo'
import { novaSenha, senhasDiferentes } from '@/componentes/validacao'
import { useDefinirNovaSenha } from './sessao'
import { ESTILO_DO_LINK, TelaDeAcesso } from './TelaDeAcesso'

const esquema = z
  .object({ senha: novaSenha, confirmacao: z.string() })
  .refine((dados) => dados.senha === dados.confirmacao, senhasDiferentes)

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
      titulo={t('conta.novaSenha')}
      aoEnviar={handleSubmit(({ senha }) =>
        definir.mutate(
          { token, senha },
          {
            onSuccess: () => {
              avisar(t('acesso.senhaTrocada'))
              void navegar('/', { replace: true })
            },
          },
        ),
      )}
    >
      <Campo
        rotulo={t('conta.novaSenha')}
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
      <MensagemDeErro>{definir.error?.message}</MensagemDeErro>
      <Botao type="submit" ocupado={definir.isPending}>
        {t('acesso.trocarEEntrar')}
      </Botao>
      {definir.isError && (
        <Link to="/esqueci-a-senha" className={`justify-self-start ${ESTILO_DO_LINK}`}>
          {t('acesso.pedirOutro')}
        </Link>
      )}
    </TelaDeAcesso>
  )
}
