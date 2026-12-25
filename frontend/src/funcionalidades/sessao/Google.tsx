import { zodResolver } from '@hookform/resolvers/zod'
import { t } from 'i18next'
import { type ReactNode, useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useLocation, useNavigate } from 'react-router'
import { z } from 'zod'
import { ErroDaApi } from '@/api/cliente'
import { Botao, estiloDeBotao } from '@/componentes/Botao'
import { Campo, MensagemDeErro } from '@/componentes/Campo'
import { informeSenha } from '@/componentes/validacao'
import { idiomaAtual } from '@/idiomas'
import { useEntrarComGoogle } from './sessao'
import { ESTILO_DO_LINK, TelaDeAcesso } from './TelaDeAcesso'

const URL_DO_GOOGLE = 'https://accounts.google.com/o/oauth2/v2/auth'
const ENTRADA = 'entrada-google' // no sessionStorage: só vale para a aba que saiu

type Entrada = { estado: string; de?: string }

/** A entrada que esta aba começou, uma só vez: a mesma volta não pode ser usada de novo. */
function retirarEntrada(): Entrada | null {
  const gravada = sessionStorage.getItem(ENTRADA)
  sessionStorage.removeItem(ENTRADA)
  return gravada && JSON.parse(gravada)
}

function LinkDoGoogle({ clienteId, de }: { clienteId: string; de?: string }) {
  const [estado] = useState(() => crypto.randomUUID())
  const [nonce] = useState(() => crypto.randomUUID()) // exigido pelo Google
  const parametros = new URLSearchParams({
    client_id: clienteId,
    redirect_uri: `${window.location.origin}/login`,
    response_type: 'id_token',
    scope: 'openid email profile',
    prompt: 'select_account',
    hl: idiomaAtual(),
    state: estado,
    nonce,
  })
  return (
    <a
      href={`${URL_DO_GOOGLE}?${parametros}`}
      onClick={() => sessionStorage.setItem(ENTRADA, JSON.stringify({ estado, de }))}
      className={`${estiloDeBotao('secundario')} gap-3`}
    >
      <svg viewBox="0 0 48 48" className="size-5 shrink-0" aria-hidden="true">
        <path
          fill="#EA4335"
          d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"
        />
        <path
          fill="#4285F4"
          d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"
        />
        <path
          fill="#FBBC05"
          d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"
        />
        <path
          fill="#34A853"
          d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"
        />
      </svg>
      {t('google.continuar')}
    </a>
  )
}

/**
 * Entrada com o Google. Sem `clienteId`, está desligada e nada aparece.
 *
 * A pessoa sai para a página do Google, que a devolve a `/login` com a credencial depois do `#`,
 * parte do endereço que o navegador não envia a nenhum servidor. O botão pronto do Google abria
 * uma janela, e o clique parecia não fazer nada quando o navegador a bloqueava.
 *
 * Quando `ligacao` existir, mostre-a no lugar da tela: ela pede a senha da conta que já usa o
 * mesmo e-mail.
 */
export function useGoogle(clienteId: string | null | undefined, de?: string) {
  const { hash } = useLocation()
  const navegar = useNavigate()
  const { mutate, reset, error, variables, isPending } = useEntrarComGoogle()
  const [falhou, setFalhou] = useState(false)
  const temConta = error instanceof ErroDaApi && error.status === 409

  useEffect(() => {
    const retorno = new URLSearchParams(hash.slice(1))
    if (!retorno.has('state')) return
    // Espera o fim da montagem: o StrictMode monta duas vezes, e a volta só vale uma
    const espera = setTimeout(() => {
      const entrada = retirarEntrada()
      const credencial = retorno.get('id_token')
      void navegar('/login', { replace: true, state: { de: entrada?.de } }) // tira do endereço
      if (credencial && entrada?.estado === retorno.get('state')) mutate({ credencial })
      else setFalhou(true)
    })
    return () => clearTimeout(espera)
  }, [hash, navegar, mutate])

  const botao: ReactNode = clienteId && (
    <div className="grid gap-2" aria-busy={isPending}>
      <LinkDoGoogle clienteId={clienteId} de={de} />
      <p role="status" className="text-suave empty:hidden">
        {isPending && t('google.entrando')}
      </p>
      <MensagemDeErro>{falhou ? t('google.naoConcluiu') : error?.message}</MensagemDeErro>
    </div>
  )
  const ligacao: ReactNode = temConta && variables && (
    <LigarConta aviso={error.message} credencial={variables.credencial} aoVoltar={reset} />
  )
  return { botao, ligacao }
}

const esquema = z.object({ senha: informeSenha })

function LigarConta({
  aviso,
  credencial,
  aoVoltar,
}: {
  aviso: string
  credencial: string
  aoVoltar: () => void
}) {
  const ligar = useEntrarComGoogle()
  const { register, handleSubmit, formState } = useForm({
    resolver: zodResolver(esquema),
    defaultValues: { senha: '' },
  })
  return (
    <TelaDeAcesso
      titulo={t('google.ligar')}
      aoEnviar={handleSubmit(({ senha }) => ligar.mutate({ credencial, senha }))}
    >
      <p role="status" className="break-words">
        {aviso}
      </p>
      <Campo
        rotulo={t('conta.senha')}
        type="password"
        autoComplete="current-password"
        erro={formState.errors.senha?.message}
        {...register('senha')}
      />
      <Link to="/esqueci-a-senha" className={`justify-self-start ${ESTILO_DO_LINK}`}>
        {t('acesso.esqueci')}
      </Link>
      <MensagemDeErro>{ligar.error?.message}</MensagemDeErro>
      <Botao type="submit" ocupado={ligar.isPending}>
        {t('google.ligarEEntrar')}
      </Botao>
      <Botao variante="secundario" onClick={aoVoltar}>
        {t('geral.voltar')}
      </Botao>
    </TelaDeAcesso>
  )
}
