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
import {
  email,
  erro,
  nomeDeUsuario,
  novaSenha,
  senhasDiferentes,
  soAlterados,
} from '@/componentes/validacao'
import { Avatar } from './Avatar'
import { ContaDaDemonstracao } from './ContaDaDemonstracao'
import { useAlterarDados, useTrocarSenha } from './consultas'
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
          <Dados conta={conta} />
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

const esquemaDosDados = (atual: Conta) =>
  z
    .object({
      nome_usuario: nomeDeUsuario,
      // Um e-mail já cadastrado pode ser trocado, mas não apagado
      email: atual.email ? email : z.union([z.literal(''), email]),
      senha_atual: z.string(),
    })
    .refine((dados) => dados.email === (atual.email ?? '') || dados.senha_atual, {
      path: ['senha_atual'],
      ...erro('conta.senhaParaEmail'),
    })

function Dados({ conta }: { conta: Conta }) {
  const alterar = useAlterarDados()
  const avisar = useAvisar()
  const { register, handleSubmit, watch, reset, formState } = useForm({
    resolver: zodResolver(esquemaDosDados(conta)),
    defaultValues: valoresDe(conta),
  })
  const { errors, dirtyFields, isDirty } = formState
  const trocaEmail = watch('email') !== (conta.email ?? '')

  return (
    <Secao titulo={t('conta.dados')}>
      <form
        noValidate
        className="grid w-full gap-4"
        onSubmit={handleSubmit((dados) =>
          alterar.mutate(soAlterados(dados, dirtyFields), {
            onSuccess: (nova) => {
              reset(valoresDe(nova))
              avisar(t('conta.dadosAtualizados'))
            },
          }),
        )}
      >
        <Campo
          rotulo={t('conta.nomeDeUsuario')}
          autoComplete="username"
          autoCapitalize="none"
          dica={t('conta.dicaDoNome')}
          erro={errors.nome_usuario?.message}
          {...register('nome_usuario')}
        />
        <Campo
          rotulo={t('conta.email')}
          type="email"
          autoComplete="email"
          readOnly={!conta.tem_senha}
          dica={conta.tem_senha ? t('conta.dicaDoEmail') : t('conta.crieUmaSenha')}
          erro={errors.email?.message}
          {...register('email')}
        />
        {trocaEmail && (
          <Campo
            rotulo={t('conta.rotuloSenhaParaEmail')}
            type="password"
            autoComplete="current-password"
            erro={errors.senha_atual?.message}
            {...register('senha_atual')}
          />
        )}
        <MensagemDeErro>{alterar.error?.message}</MensagemDeErro>
        <Botao
          type="submit"
          className="justify-self-start"
          disabled={!isDirty}
          ocupado={alterar.isPending}
        >
          {t('conta.salvarDados')}
        </Botao>
      </form>
    </Secao>
  )
}

const valoresDe = (conta: Conta) => ({
  nome_usuario: conta.nome_usuario,
  email: conta.email ?? '',
  senha_atual: '',
})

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
