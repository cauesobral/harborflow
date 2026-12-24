import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Navigate, useLocation } from 'react-router'
import { z } from 'zod'
import { Botao } from '@/componentes/Botao'
import { Campo, MensagemDeErro } from '@/componentes/Campo'
import { useTitulo } from '@/componentes/useTitulo'
import { useEntrar, useSessao } from './sessao'

const esquema = z.object({
  nome_usuario: z.string().trim().min(1, 'Informe o usuário.'),
  senha: z.string().min(1, 'Informe a senha.'),
})

export function PaginaDeLogin() {
  useTitulo('Entrar')
  const { data: usuario } = useSessao()
  const entrar = useEntrar()
  const destino = useLocation().state as { de?: string } | null
  const { register, handleSubmit, formState } = useForm({
    resolver: zodResolver(esquema),
    defaultValues: { nome_usuario: '', senha: '' },
  })

  if (usuario) return <Navigate to={destino?.de ?? '/'} replace />

  return (
    <main className="grid min-h-dvh grid-rows-[16rem_1fr] md:grid-cols-[1.1fr_1fr] md:grid-rows-1">
      <div className="grid place-items-center bg-linear-to-b from-creme from-46% to-agua to-46% p-8">
        <img src="/logo.svg" alt="HarborFlow" className="max-h-full w-[min(26rem,90%)]" />
      </div>
      <form
        noValidate
        onSubmit={handleSubmit((credenciais) => entrar.mutate(credenciais))}
        className="mx-auto grid w-full max-w-sm content-center gap-4 px-5 py-8"
      >
        <h1>Entrar</h1>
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
        <MensagemDeErro>{entrar.error?.message}</MensagemDeErro>
        <Botao type="submit" ocupado={entrar.isPending}>
          Entrar
        </Botao>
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
      </form>
    </main>
  )
}
