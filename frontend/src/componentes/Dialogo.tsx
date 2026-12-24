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
          Voltar
        </Botao>
        <Botao variante={perigo ? 'perigo' : 'principal'} ocupado={ocupado} onClick={aoConfirmar}>
          {acao}
        </Botao>
      </div>
    </Dialogo>
  )
}
