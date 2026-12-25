import { zodResolver } from '@hookform/resolvers/zod'
import { t } from 'i18next'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useLocation, useNavigate } from 'react-router'
import { z } from 'zod'
import { ErroDaApi } from '@/api/cliente'
import { Botao } from '@/componentes/Botao'
import { Campo, MensagemDeErro } from '@/componentes/Campo'
import { nomeDeUsuario, novaSenha, senhasDiferentes } from '@/componentes/validacao'
import { useConfirmarCadastro } from './sessao'
import { ESTILO_DO_LINK, TelaDeAcesso } from './TelaDeAcesso'

const esquema = z
  .object({ nome_usuario: nomeDeUsuario, senha: novaSenha, confirmacao: z.string() })
  .refine((dados) => dados.senha === dados.confirmacao, senhasDiferentes)

/** Aberta pelo link do cadastro, que traz o código depois do `#`. */
export function PaginaDeConfirmacao() {
  const token = useLocation().hash.slice(1)
  const confirmar = useConfirmarCadastro()
  const navegar = useNavigate()
  const { register, handleSubmit, formState } = useForm({
    resolver: zodResolver(esquema),
    defaultValues: { nome_usuario: '', senha: '', confirmacao: '' },
  })
  const { errors } = formState
  // Com o nome em uso (409), o link continua valendo
  const linkPerdido = confirmar.error instanceof ErroDaApi && confirmar.error.status === 422

  if (!token) return <Navigate to="/cadastro" replace />

  return (
    <TelaDeAcesso
      titulo={t('acesso.criarNova')}
      aoEnviar={handleSubmit(({ nome_usuario, senha }) =>
        confirmar.mutate(
          { token, nome_usuario, senha },
          { onSuccess: () => void navegar('/', { replace: true }) },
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
      <MensagemDeErro>{confirmar.error?.message}</MensagemDeErro>
      <Botao type="submit" ocupado={confirmar.isPending}>
        {t('acesso.criarConta')}
      </Botao>
      {linkPerdido && (
        <Link to="/cadastro" className={`justify-self-start ${ESTILO_DO_LINK}`}>
          {t('acesso.pedirOutro')}
        </Link>
      )}
    </TelaDeAcesso>
  )
}
