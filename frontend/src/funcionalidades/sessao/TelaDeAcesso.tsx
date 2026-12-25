import { t } from 'i18next'
import type { FormEventHandler, ReactNode } from 'react'
import { Link } from 'react-router'
import { useTitulo } from '@/componentes/useTitulo'
import { SeletorDeIdioma } from '@/idiomas/SeletorDeIdioma'

export const ESTILO_DO_LINK = 'font-medium underline underline-offset-4 hover:text-laranja'

/** Moldura das telas abertas a quem não está conectado: a marca de um lado, o formulário do outro. */
export function TelaDeAcesso({
  titulo,
  aoEnviar,
  children,
}: {
  titulo: string
  aoEnviar?: FormEventHandler
  children: ReactNode
}) {
  useTitulo(titulo)
  return (
    <main className="grid min-h-dvh grid-rows-[16rem_1fr] md:grid-cols-[1.1fr_1fr] md:grid-rows-1">
      <div className="grid place-items-center bg-linear-to-b from-creme from-46% to-agua to-46% p-8">
        <img src="/logo.svg" alt="HarborFlow" className="max-h-full w-[min(26rem,90%)]" />
      </div>
      <form
        noValidate
        onSubmit={aoEnviar}
        className="mx-auto grid w-full max-w-sm content-center gap-4 px-5 py-8"
      >
        <h1>{titulo}</h1>
        {children}
        <p className="border-linha border-t pt-4 text-sm text-suave">
          {t('acesso.oQueE')}{' '}
          <Link to="/privacidade" className={ESTILO_DO_LINK}>
            {t('privacidade.titulo')}
          </Link>{' '}
          <Link to="/status" className={`ms-2 ${ESTILO_DO_LINK}`}>
            {t('acesso.status')}
          </Link>
        </p>
        <SeletorDeIdioma lugar="rodape" />
      </form>
    </main>
  )
}
