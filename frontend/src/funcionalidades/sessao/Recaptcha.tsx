import { t } from 'i18next'
import { type ReactNode, useEffect, useRef, useState } from 'react'
import { MensagemDeErro } from '@/componentes/Campo'
import { idiomaAtual } from '@/idiomas'

type Grecaptcha = {
  ready: (pronto: () => void) => void
  render: (
    elemento: HTMLElement,
    opcoes: {
      sitekey: string
      hl: string

      callback: (resposta: string) => void
      'expired-callback': () => void
      'error-callback': () => void
    },
  ) => number
}

declare global {
  interface Window {
    grecaptcha?: Grecaptcha
  }
}

const URL_DO_SCRIPT = 'https://www.google.com/recaptcha/api.js?render=explicit&hl='
let carregamento: Promise<Grecaptcha> | null = null

/** Baixa o script do Google uma só vez, e só quando uma tela precisa dele. */
function carregar(): Promise<Grecaptcha> {
  carregamento ??= new Promise<Grecaptcha>((resolver, rejeitar) => {
    const script = document.createElement('script')
    script.src = URL_DO_SCRIPT + idiomaAtual()
    script.async = true
    script.onload = () => {
      const google = window.grecaptcha
      if (google) google.ready(() => resolver(google))
      else rejeitar(new Error('reCAPTCHA ausente'))
    }
    script.onerror = () => {
      script.remove()
      rejeitar(new Error('reCAPTCHA bloqueado'))
    }
    document.head.append(script)
  }).catch((erro) => {
    carregamento = null // a próxima tela tenta de novo
    throw erro
  })
  return carregamento
}

function Caixa({ chave, aoMudar }: { chave: string; aoMudar: (resposta: string | null) => void }) {
  const lugar = useRef<HTMLDivElement>(null)
  const [falhou, setFalhou] = useState(false)

  useEffect(() => {
    // O Google não deixa usar o mesmo elemento duas vezes
    const elemento = document.createElement('div')
    lugar.current?.append(elemento)
    let ativo = true
    carregar()
      .then((google) => {
        if (!ativo) return
        google.render(elemento, {
          sitekey: chave,
          // O script é baixado uma vez só, e o idioma pode ter mudado depois
          hl: idiomaAtual(),

          callback: aoMudar,
          'expired-callback': () => aoMudar(null),
          'error-callback': () => setFalhou(true),
        })
      })
      .catch(() => ativo && setFalhou(true))
    return () => {
      ativo = false
      elemento.remove()
    }
  }, [chave, aoMudar])

  return (
    <>
      <div ref={lugar} className="min-h-[78px]" />
      {falhou && <MensagemDeErro>{t('recaptcha.naoCarregou')}</MensagemDeErro>}
    </>
  )
}

/**
 * Caixa "Não sou um robô". Sem `chave`, a API não exige a verificação e nada aparece.
 * Cada resposta vale para um só pedido: chame `renovar` quando ele falhar.
 */
export function useRecaptcha(chave: string | null | undefined) {
  const [resposta, setResposta] = useState<string | null>(null)
  const [tentativa, setTentativa] = useState(0)
  const [faltou, setFaltou] = useState(false)

  const caixa: ReactNode = chave && (
    <div>
      <Caixa key={tentativa} chave={chave} aoMudar={setResposta} />
      {faltou && !resposta && <MensagemDeErro>{t('recaptcha.marque')}</MensagemDeErro>}
    </div>
  )

  return {
    caixa,
    /** Chama `enviar` com a resposta ou, se ela faltar, avisa na tela. */
    comResposta: (enviar: (recaptcha: string | null) => void) => {
      setFaltou(!!chave && !resposta)
      if (!chave || resposta) enviar(resposta)
    },
    renovar: () => {
      setResposta(null)
      setFaltou(false)
      setTentativa((atual) => atual + 1)
    },
  }
}
