import { zodResolver } from '@hookform/resolvers/zod'
import { type ReactNode, useEffect, useRef, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'
import { z } from 'zod'
import { ErroDaApi } from '@/api/cliente'
import { Botao } from '@/componentes/Botao'
import { Campo, MensagemDeErro } from '@/componentes/Campo'
import { useEntrarComGoogle } from './sessao'
import { ESTILO_DO_LINK, TelaDeAcesso } from './TelaDeAcesso'

type Identidade = {
  initialize: (opcoes: {
    client_id: string
    callback: (resposta: { credential: string }) => void
  }) => void
  renderButton: (
    elemento: HTMLElement,
    opcoes: {
      type: 'standard'
      text: 'continue_with'
      width: number
      locale: string
      click_listener: () => void
    },
  ) => void
}

declare global {
  interface Window {
    google?: { accounts: { id: Identidade } }
  }
}

const URL_DO_SCRIPT = 'https://accounts.google.com/gsi/client'
const LARGURA_MAXIMA = 400 // limite do Google
let carregamento: Promise<Identidade> | null = null
let aoReceber: (credencial: string) => void = () => {}

/** Baixa o script do Google e o inicia uma só vez, como ele exige. */
function carregar(clienteId: string): Promise<Identidade> {
  carregamento ??= new Promise<Identidade>((resolver, rejeitar) => {
    const script = document.createElement('script')
    script.src = URL_DO_SCRIPT
    script.async = true
    script.onload = () => {
      const identidade = window.google?.accounts.id
      if (!identidade) return rejeitar(new Error('Google ausente'))
      identidade.initialize({
        client_id: clienteId,
        callback: ({ credential }) => aoReceber(credential),
      })
      resolver(identidade)
    }
    script.onerror = () => {
      script.remove()
      rejeitar(new Error('Google bloqueado'))
    }
    document.head.append(script)
  }).catch((erro) => {
    carregamento = null // a próxima tela tenta de novo
    throw erro
  })
  return carregamento
}

function BotaoDoGoogle({
  clienteId,
  aoClicar,
  aoEntrar,
}: {
  clienteId: string
  aoClicar: () => void
  aoEntrar: (credencial: string) => void
}) {
  const lugar = useRef<HTMLDivElement>(null)
  const [falhou, setFalhou] = useState(false)

  useEffect(() => {
    const elemento = lugar.current
    if (!elemento) return
    let ativo = true
    let redesenhar = () => {}
    aoReceber = aoEntrar
    carregar(clienteId)
      .then((identidade) => {
        if (!ativo) return
        let larguraDaJanela = 0
        // O botão tem largura fixa: ao girar o celular, precisa ser desenhado de novo
        redesenhar = () => {
          if (window.innerWidth === larguraDaJanela) return
          larguraDaJanela = window.innerWidth
          elemento.replaceChildren()
          identidade.renderButton(elemento, {
            type: 'standard',
            text: 'continue_with',
            width: Math.min(elemento.clientWidth, LARGURA_MAXIMA),
            locale: 'pt-BR',
            click_listener: aoClicar,
          })
        }
        redesenhar()
        window.addEventListener('resize', redesenhar)
      })
      .catch(() => ativo && setFalhou(true))
    return () => {
      ativo = false
      aoReceber = () => {}
      window.removeEventListener('resize', redesenhar)
      elemento.replaceChildren()
    }
  }, [clienteId, aoClicar, aoEntrar])

  return (
    <>
      <div ref={lugar} className="min-h-11" />
      {falhou && (
        <MensagemDeErro>
          O botão do Google não carregou. Confira a conexão ou o bloqueador de anúncios e recarregue
          a página.
        </MensagemDeErro>
      )}
    </>
  )
}

/**
 * Entrada com o Google. Sem `clienteId`, está desligada e nada aparece.
 * Quando `ligacao` existir, mostre-a no lugar da tela: ela pede a senha da conta que já usa o
 * mesmo e-mail.
 */
export function useGoogle(clienteId: string | null | undefined) {
  const { mutate, reset, error, variables, isPending } = useEntrarComGoogle()
  // O Google não avisa quando a janela é bloqueada ou fechada: sem isto, o clique parece não
  // fazer nada
  const [clicou, setClicou] = useState(false)
  const [aoClicar] = useState(() => () => {
    reset()
    setClicou(true)
  })
  const [aoEntrar] = useState(() => (credencial: string) => {
    setClicou(false)
    mutate({ credencial })
  })
  const temConta = error instanceof ErroDaApi && error.status === 409

  const botao: ReactNode = clienteId && (
    <div className="grid gap-2" aria-busy={isPending}>
      <BotaoDoGoogle clienteId={clienteId} aoClicar={aoClicar} aoEntrar={aoEntrar} />
      <p role="status" className="text-suave empty:hidden">
        {isPending && 'Entrando…'}
        {clicou &&
          'Escolha a conta na janela do Google. Se ela não abriu, permita pop-ups para este site e clique de novo.'}
      </p>
      <MensagemDeErro>{error?.message}</MensagemDeErro>
    </div>
  )
  const ligacao: ReactNode = temConta && variables && (
    <LigarConta aviso={error.message} credencial={variables.credencial} aoVoltar={reset} />
  )
  return { botao, ligacao }
}

const esquema = z.object({ senha: z.string().min(1, 'Informe a senha.') })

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
      titulo="Ligar ao Google"
      aoEnviar={handleSubmit(({ senha }) => ligar.mutate({ credencial, senha }))}
    >
      <p role="status" className="break-words">
        {aviso}
      </p>
      <Campo
        rotulo="Senha"
        type="password"
        autoComplete="current-password"
        erro={formState.errors.senha?.message}
        {...register('senha')}
      />
      <Link to="/esqueci-a-senha" className={`justify-self-start ${ESTILO_DO_LINK}`}>
        Esqueci a senha
      </Link>
      <MensagemDeErro>{ligar.error?.message}</MensagemDeErro>
      <Botao type="submit" ocupado={ligar.isPending}>
        Ligar e entrar
      </Botao>
      <Botao variante="secundario" onClick={aoVoltar}>
        Voltar
      </Botao>
    </TelaDeAcesso>
  )
}
