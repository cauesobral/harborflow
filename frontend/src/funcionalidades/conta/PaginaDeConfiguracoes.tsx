import { zodResolver } from '@hookform/resolvers/zod'
import { t } from 'i18next'
import { type ReactNode, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Trans } from 'react-i18next'
import { z } from 'zod'
import type { Conta } from '@/api/cliente'
import { usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Campo, MensagemDeErro } from '@/componentes/Campo'
import { Pagina } from '@/componentes/Pagina'
import { email, erro, nomeDeUsuario, novaSenha, senhasDiferentes } from '@/componentes/validacao'
import { Avatar } from './Avatar'
import { ContaDaDemonstracao } from './ContaDaDemonstracao'
import { useAlterarNome, usePedirTrocaDeEmail, useTrocarSenha } from './consultas'
import { DialogoDaFoto } from './DialogoDaFoto'
import { DialogoDeExclusao } from './DialogoDeExclusao'

export function PaginaDeConfiguracoes() {
  const { usuario: conta } = usePorto()
  return (
    <Pagina titulo={t('conta.tituloDasConfiguracoes')}>
      {conta.perfil === 'VISITANTE' ? (
        <div className="max-w-prose">
          <ContaDaDemonstracao />
        </div>
      ) : (
        <div className="grid max-w-xl gap-10">
          <Imagem conta={conta} />
          <Nome conta={conta} />
          <Email conta={conta} />
          <Senha conta={conta} />
          <Exclusao conta={conta} />
        </div>
      )}
    </Pagina>
  )
}

function Secao({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section className="grid justify-items-start gap-4">
      <h2>{titulo}</h2>
      {children}
    </section>
  )
}

function Imagem({ conta }: { conta: Conta }) {
  const [aberta, setAberta] = useState(false)
  return (
    <Secao titulo={t('conta.imagem')}>
      <div className="flex flex-wrap items-center gap-5">
        <Avatar conta={conta} tamanho="grande" />
        <Botao variante="secundario" onClick={() => setAberta(true)}>
          {t('conta.alterarSoImagem')}
        </Botao>
      </div>
      {aberta && <DialogoDaFoto conta={conta} aoFechar={() => setAberta(false)} />}
    </Secao>
  )
}

const esquemaDoNome = z.object({ nome_usuario: nomeDeUsuario })

function Nome({ conta }: { conta: Conta }) {
  const alterar = useAlterarNome()
  const avisar = useAvisar()
  const { register, handleSubmit, reset, formState } = useForm({
    resolver: zodResolver(esquemaDoNome),
    defaultValues: { nome_usuario: conta.nome_usuario },
  })

  return (
    <Secao titulo={t('conta.nomeDeUsuario')}>
      <form
        noValidate
        className="grid w-full gap-4"
        onSubmit={handleSubmit((dados) =>
          alterar.mutate(dados, {
            onSuccess: ({ nome_usuario }) => {
              reset({ nome_usuario })
              avisar(t('conta.nomeTrocado'))
            },
          }),
        )}
      >
        <Campo
          rotulo={t('conta.nomeDeUsuario')}
          autoComplete="username"
          autoCapitalize="none"
          dica={t('conta.dicaDoNome')}
          erro={formState.errors.nome_usuario?.message}
          {...register('nome_usuario')}
        />
        <MensagemDeErro>{alterar.error?.message}</MensagemDeErro>
        <Botao
          type="submit"
          className="justify-self-start"
          disabled={!formState.isDirty}
          ocupado={alterar.isPending}
        >
          {t('conta.salvarNome')}
        </Botao>
      </form>
    </Secao>
  )
}

const esquemaDoEmail = z.object({
  email,
  senha_atual: z.string().min(1, erro('conta.senhaParaEmail')),
})

/** Só envia o link: o e-mail muda quando ele é aberto, em `PaginaDaTrocaDeEmail`. */
function Email({ conta }: { conta: Conta }) {
  const pedir = usePedirTrocaDeEmail()
  const atual = conta.email ?? ''
  const { register, handleSubmit, watch, reset, formState } = useForm({
    resolver: zodResolver(esquemaDoEmail),
    defaultValues: { email: atual, senha_atual: '' },
  })
  const { errors } = formState
  const mudou = watch('email') !== atual

  return (
    <Secao titulo={t('conta.email')}>
      <form
        noValidate
        className="grid w-full gap-4"
        onSubmit={handleSubmit((dados) => pedir.mutate(dados, { onSuccess: () => reset() }))}
      >
        <Campo
          rotulo={t('conta.email')}
          type="email"
          autoComplete="email"
          readOnly={!conta.tem_senha}
          dica={conta.tem_senha ? t('conta.dicaDoEmail') : t('conta.crieUmaSenha')}
          erro={errors.email?.message}
          {...register('email')}
        />
        {mudou && (
          <Campo
            rotulo={t('conta.rotuloSenhaParaEmail')}
            type="password"
            autoComplete="current-password"
            erro={errors.senha_atual?.message}
            {...register('senha_atual')}
          />
        )}
        <MensagemDeErro>{pedir.error?.message}</MensagemDeErro>
        {pedir.isSuccess && (
          <p role="status">
            <Trans
              i18nKey="conta.linkDaTroca"
              values={{ email: pedir.variables.email }}
              components={{ forte: <strong className="break-words" /> }}
            />
          </p>
        )}
        {conta.tem_senha && (
          <Botao
            type="submit"
            className="justify-self-start"
            disabled={!mudou}
            ocupado={pedir.isPending}
          >
            {t('acesso.enviarLink')}
          </Botao>
        )}
      </form>
    </Secao>
  )
}

const esquemaDaSenha = z
  .object({
    senha_atual: z.string().min(1, erro('conta.informeSenhaAtual')),
    senha_nova: novaSenha,
    confirmacao: z.string(),
  })
  .refine((dados) => dados.senha_nova === dados.confirmacao, senhasDiferentes)

function Senha({ conta }: { conta: Conta }) {
  const trocar = useTrocarSenha()
  const avisar = useAvisar()
  const { register, handleSubmit, reset, formState } = useForm({
    resolver: zodResolver(esquemaDaSenha),
    defaultValues: { senha_atual: '', senha_nova: '', confirmacao: '' },
  })
  const { errors } = formState

  if (!conta.tem_senha) {
    return (
      <Secao titulo={t('conta.senha')}>
        <p>
          <Trans i18nKey="conta.semSenha" components={{ forte: <strong /> }} />
        </p>
      </Secao>
    )
  }
  return (
    <Secao titulo={t('conta.senha')}>
      <form
        noValidate
        className="grid w-full gap-4"
        onSubmit={handleSubmit(({ senha_atual, senha_nova }) =>
          trocar.mutate(
            { senha_atual, senha_nova },
            {
              onSuccess: () => {
                reset()
                avisar(t('conta.senhaTrocada'))
              },
            },
          ),
        )}
      >
        <Campo
          rotulo={t('conta.senhaAtual')}
          type="password"
          autoComplete="current-password"
          erro={errors.senha_atual?.message}
          {...register('senha_atual')}
        />
        <Campo
          rotulo={t('conta.novaSenha')}
          type="password"
          autoComplete="new-password"
          dica={t('conta.dicaDaSenha')}
          erro={errors.senha_nova?.message}
          {...register('senha_nova')}
        />
        <Campo
          rotulo={t('conta.repitaNova')}
          type="password"
          autoComplete="new-password"
          erro={errors.confirmacao?.message}
          {...register('confirmacao')}
        />
        <MensagemDeErro>{trocar.error?.message}</MensagemDeErro>
        <Botao type="submit" className="justify-self-start" ocupado={trocar.isPending}>
          {t('conta.trocarSenha')}
        </Botao>
      </form>
    </Secao>
  )
}

function Exclusao({ conta }: { conta: Conta }) {
  const [aberta, setAberta] = useState(false)
  return (
    <Secao titulo={t('conta.excluirConta')}>
      <p>{t('conta.exclusaoResumo')}</p>
      <Botao variante="perigo" onClick={() => setAberta(true)}>
        {t('conta.excluirMinha')}
      </Botao>
      {aberta && <DialogoDeExclusao conta={conta} aoFechar={() => setAberta(false)} />}
    </Secao>
  )
}
