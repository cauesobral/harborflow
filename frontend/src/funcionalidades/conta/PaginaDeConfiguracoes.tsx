import { zodResolver } from '@hookform/resolvers/zod'
import { type ReactNode, useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import type { Conta } from '@/api/cliente'
import { usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Campo, MensagemDeErro } from '@/componentes/Campo'
import { Pagina } from '@/componentes/Pagina'
import { email, nomeDeUsuario, novaSenha, soAlterados } from '@/componentes/validacao'
import { Avatar } from './Avatar'
import { ContaDaDemonstracao } from './ContaDaDemonstracao'
import { useAlterarDados, useTrocarSenha } from './consultas'
import { DialogoDaFoto } from './DialogoDaFoto'
import { DialogoDeExclusao } from './DialogoDeExclusao'

export function PaginaDeConfiguracoes() {
  const { usuario: conta } = usePorto()
  return (
    <Pagina titulo="Configurações da conta">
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
    <Secao titulo="Imagem">
      <div className="flex flex-wrap items-center gap-5">
        <Avatar conta={conta} tamanho="grande" />
        <Botao variante="secundario" onClick={() => setAberta(true)}>
          Alterar imagem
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
      error: 'Informe a senha para trocar o e-mail.',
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
    <Secao titulo="Dados">
      <form
        noValidate
        className="grid w-full gap-4"
        onSubmit={handleSubmit((dados) =>
          alterar.mutate(soAlterados(dados, dirtyFields), {
            onSuccess: (nova) => {
              reset(valoresDe(nova))
              avisar('Dados atualizados.')
            },
          }),
        )}
      >
        <Campo
          rotulo="Nome de usuário"
          autoComplete="username"
          autoCapitalize="none"
          dica="É com ele que você entra."
          erro={errors.nome_usuario?.message}
          {...register('nome_usuario')}
        />
        <Campo
          rotulo="E-mail"
          type="email"
          autoComplete="email"
          readOnly={!conta.tem_senha}
          dica={
            conta.tem_senha
              ? 'Usado para recuperar a senha.'
              : 'Para trocar o e-mail, crie uma senha antes.'
          }
          erro={errors.email?.message}
          {...register('email')}
        />
        {trocaEmail && (
          <Campo
            rotulo="Senha, para trocar o e-mail"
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
          Salvar dados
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
    senha_atual: z.string().min(1, 'Informe a senha atual.'),
    senha_nova: novaSenha,
    confirmacao: z.string(),
  })
  .refine((dados) => dados.senha_nova === dados.confirmacao, {
    path: ['confirmacao'],
    error: 'As senhas não são iguais.',
  })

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
      <Secao titulo="Senha">
        <p>
          Você entra com o Google e ainda não tem uma senha do HarborFlow. Para criar uma, saia e
          use <strong>Esqueci a senha</strong> na tela de entrada, com o e-mail da conta.
        </p>
      </Secao>
    )
  }
  return (
    <Secao titulo="Senha">
      <form
        noValidate
        className="grid w-full gap-4"
        onSubmit={handleSubmit(({ senha_atual, senha_nova }) =>
          trocar.mutate(
            { senha_atual, senha_nova },
            {
              onSuccess: () => {
                reset()
                avisar('Senha trocada. As sessões em outros aparelhos foram encerradas.')
              },
            },
          ),
        )}
      >
        <Campo
          rotulo="Senha atual"
          type="password"
          autoComplete="current-password"
          erro={errors.senha_atual?.message}
          {...register('senha_atual')}
        />
        <Campo
          rotulo="Nova senha"
          type="password"
          autoComplete="new-password"
          dica="Ao menos 8 caracteres."
          erro={errors.senha_nova?.message}
          {...register('senha_nova')}
        />
        <Campo
          rotulo="Repita a nova senha"
          type="password"
          autoComplete="new-password"
          erro={errors.confirmacao?.message}
          {...register('confirmacao')}
        />
        <MensagemDeErro>{trocar.error?.message}</MensagemDeErro>
        <Botao type="submit" className="justify-self-start" ocupado={trocar.isPending}>
          Trocar senha
        </Botao>
      </form>
    </Secao>
  )
}

function Exclusao({ conta }: { conta: Conta }) {
  const [aberta, setAberta] = useState(false)
  return (
    <Secao titulo="Excluir conta">
      <p>Apaga a conta, a imagem e os seus relatórios. Não há como desfazer.</p>
      <Botao variante="perigo" onClick={() => setAberta(true)}>
        Excluir minha conta
      </Botao>
      {aberta && <DialogoDeExclusao conta={conta} aoFechar={() => setAberta(false)} />}
    </Secao>
  )
}
