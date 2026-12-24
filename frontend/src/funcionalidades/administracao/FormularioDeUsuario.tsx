import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { api, ler, type Perfil, type Usuario } from '@/api/cliente'
import { usePorto, usePortos } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Campo, MarcarOpcao, MensagemDeErro, Selecao } from '@/componentes/Campo'
import { Dialogo } from '@/componentes/Dialogo'
import { email, nomeDeUsuario, novaSenha } from '@/componentes/validacao'

export const CHAVE_DOS_USUARIOS = ['usuarios'] as const
export const PERFIS: Record<Perfil, string> = {
  OPERADOR: 'Operador',
  ADMINISTRADOR: 'Administrador',
  CONSULTA: 'Consulta',
  VISITANTE: 'Visitante',
}
// O visitante nasce de um script, entra sem senha e não muda de perfil
const PERFIS_COM_SENHA = ['CONSULTA', 'OPERADOR', 'ADMINISTRADOR'] as const

const base = z.object({
  nome_usuario: nomeDeUsuario,
  email: z.union([z.literal(''), email]),
  perfil: z.enum([...PERFIS_COM_SENHA, 'VISITANTE']),
  porto_id: z.string(),
  ativo: z.boolean(),
})
const novo = base.extend({ senha: novaSenha })
// Na edição, a senha vazia mantém a atual
const edicao = base.extend({ senha: z.union([z.literal(''), novaSenha]) })
// Um e-mail já cadastrado pode ser trocado, mas não apagado
const edicaoComEmail = edicao.extend({ email })
type Dados = z.infer<typeof edicao>

export function FormularioDeUsuario({ alvo, aoFechar }: { alvo?: Usuario; aoFechar: () => void }) {
  const { porto, usuario: autor } = usePorto()
  const { data: portos = [] } = usePortos()
  const avisar = useAvisar()
  const consultas = useQueryClient()
  const propriaConta = alvo?.id === autor.id
  const visitante = alvo?.perfil === 'VISITANTE'

  const salvar = useMutation({
    mutationFn: ({ nome_usuario, email, senha, perfil, porto_id, ativo }: Dados) => {
      const acesso = {
        perfil,
        porto_id: perfil === 'OPERADOR' ? porto_id : null,
        email: email || null,
      }
      return alvo
        ? ler(
            api.PATCH('/api/v1/usuarios/{usuario_id}', {
              params: { path: { usuario_id: alvo.id } },
              body: { ...acesso, ativo, senha: senha || null },
            }),
          )
        : ler(api.POST('/api/v1/usuarios', { body: { ...acesso, nome_usuario, senha } }))
    },
    onSuccess: ({ nome_usuario }) => {
      void consultas.invalidateQueries({ queryKey: CHAVE_DOS_USUARIOS })
      aoFechar()
      avisar(`Usuário ${nome_usuario} ${alvo ? 'atualizado' : 'criado'}.`)
    },
  })
  const { register, handleSubmit, watch, formState } = useForm<Dados>({
    resolver: zodResolver(alvo?.email ? edicaoComEmail : alvo ? edicao : novo),
    defaultValues: {
      nome_usuario: alvo?.nome_usuario ?? '',
      email: alvo?.email ?? '',
      senha: '',
      perfil: alvo?.perfil ?? 'OPERADOR',
      porto_id: alvo?.porto_id ?? porto.id,
      ativo: alvo?.ativo ?? true,
    },
  })
  const { errors } = formState

  return (
    <Dialogo titulo={alvo ? `Editar ${alvo.nome_usuario}` : 'Criar usuário'} aoFechar={aoFechar}>
      <form
        noValidate
        className="grid gap-4"
        onSubmit={handleSubmit((dados) => salvar.mutate(dados))}
      >
        {!alvo && (
          <Campo
            rotulo="Nome de usuário"
            autoComplete="off"
            erro={errors.nome_usuario?.message}
            {...register('nome_usuario')}
          />
        )}
        {visitante ? (
          <p className="text-suave">
            Conta da demonstração, que abre sem senha e só para consulta. Desative-a para fechar a
            demonstração.
          </p>
        ) : (
          <>
            <Campo
              rotulo="E-mail"
              type="email"
              autoComplete="off"
              dica="Necessário para recuperar a senha."
              erro={errors.email?.message}
              {...register('email')}
            />
            <Campo
              rotulo={alvo ? 'Nova senha' : 'Senha'}
              type="password"
              autoComplete="new-password"
              dica={
                alvo
                  ? 'Deixe em branco para manter a atual. Trocar a senha encerra as sessões abertas.'
                  : 'Ao menos 8 caracteres.'
              }
              erro={errors.senha?.message}
              {...register('senha')}
            />
          </>
        )}
        {propriaConta ? (
          <p className="text-suave">
            Você não pode desativar a própria conta nem mudar o próprio perfil.
          </p>
        ) : (
          <>
            {!visitante && (
              <Selecao rotulo="Perfil" {...register('perfil')}>
                {PERFIS_COM_SENHA.map((perfil) => (
                  <option key={perfil} value={perfil}>
                    {PERFIS[perfil]}
                  </option>
                ))}
              </Selecao>
            )}
            {watch('perfil') === 'OPERADOR' && (
              <Selecao rotulo="Porto" {...register('porto_id')}>
                {portos.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.nome}
                  </option>
                ))}
              </Selecao>
            )}
            {alvo && <MarcarOpcao rotulo="Conta ativa" {...register('ativo')} />}
          </>
        )}
        <MensagemDeErro>{salvar.error?.message}</MensagemDeErro>
        <div className="flex flex-wrap justify-end gap-3">
          <Botao variante="secundario" onClick={aoFechar}>
            Voltar
          </Botao>
          <Botao type="submit" ocupado={salvar.isPending}>
            {alvo ? 'Salvar' : 'Criar usuário'}
          </Botao>
        </div>
      </form>
    </Dialogo>
  )
}
