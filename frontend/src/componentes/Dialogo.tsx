import { t } from 'i18next'
import { type ReactNode, useEffect, useId, useRef } from 'react'
import { Botao } from './Botao'
import { MensagemDeErro } from './Campo'

type Props = { titulo: string; aoFechar: () => void; children: ReactNode }

/** Janela modal nativa: o navegador cuida do foco, da tecla Esc e do fundo inerte. */
export function Dialogo({ titulo, aoFechar, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  const id = useId()

  useEffect(() => {
    const dialogo = ref.current
    dialogo?.showModal()
    return () => dialogo?.close()
  }, [])

  return (
    <dialog
      ref={ref}
      aria-labelledby={id}
      onCancel={(evento) => {
        evento.preventDefault()
        aoFechar()
      }}
      className="m-auto w-[min(36rem,calc(100vw-2rem))] rounded-lg p-6 text-tinta backdrop:bg-tinta/50"
    >
      <h2 id={id} className="mb-4">
        {titulo}
      </h2>
      {children}
    </dialog>
  )
}

/** Janela com campos, mensagem de erro e os botões de voltar e enviar. */
export function DialogoDeFormulario({
  titulo,
  acao,
  children,
  ocupado,
  desabilitado = false,
  erro,
  aoEnviar,
  aoFechar,
}: Props & {
  acao: string
  ocupado: boolean
  desabilitado?: boolean
  erro?: string
  aoEnviar: () => void
}) {
  return (
    <Dialogo titulo={titulo} aoFechar={aoFechar}>
      <form
        className="grid gap-5"
        onSubmit={(evento) => {
          evento.preventDefault()
          aoEnviar()
        }}
      >
        {children}
        <RodapeDoFormulario
          acao={acao}
          ocupado={ocupado}
          desabilitado={desabilitado}
          erro={erro}
          aoFechar={aoFechar}
        />
      </form>
    </Dialogo>
  )
}

/** A mensagem de erro e os botões de voltar e enviar, iguais em todo formulário de uma janela. */
export function RodapeDoFormulario({
  acao,
  ocupado,
  desabilitado = false,
  perigo = false,
  erro,
  aoFechar,
}: {
  acao: string
  ocupado: boolean
  desabilitado?: boolean
  perigo?: boolean
  erro?: string
  aoFechar: () => void
}) {
  return (
    <>
      <MensagemDeErro>{erro}</MensagemDeErro>
      <div className="flex flex-wrap justify-end gap-3">
        <Botao variante="secundario" onClick={aoFechar}>
          {t('geral.voltar')}
        </Botao>
        <Botao
          type="submit"
          variante={perigo ? 'perigo' : 'principal'}
          ocupado={ocupado}
          disabled={desabilitado}
        >
          {acao}
        </Botao>
      </div>
    </>
  )
}

export function Confirmacao({
  titulo,
  acao,
  children,
  ocupado,
  erro,
  perigo = false,
  aoConfirmar,
  aoFechar,
}: Props & {
  acao: string
  ocupado: boolean
  erro?: string
  perigo?: boolean
  aoConfirmar: () => void
}) {
  return (
    <Dialogo titulo={titulo} aoFechar={aoFechar}>
      <p className="mb-5">{children}</p>
      <MensagemDeErro>{erro}</MensagemDeErro>
      <div className="mt-5 flex flex-wrap justify-end gap-3">
        <Botao variante="secundario" onClick={aoFechar}>
          {t('geral.voltar')}
        </Botao>
        <Botao variante={perigo ? 'perigo' : 'principal'} ocupado={ocupado} onClick={aoConfirmar}>
          {acao}
        </Botao>
      </div>
    </Dialogo>
  )
}
