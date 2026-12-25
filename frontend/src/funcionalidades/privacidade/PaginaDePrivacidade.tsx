import { type ParseKeys, t } from 'i18next'
import type { ReactNode } from 'react'
import { Trans } from 'react-i18next'
import { Link } from 'react-router'
import { useTitulo } from '@/componentes/useTitulo'
import { SeletorDeIdioma } from '@/idiomas/SeletorDeIdioma'

const ESTILO_DO_LINK = 'font-medium underline underline-offset-4 hover:text-laranja'
const CONTATO = 'harborflow.official@gmail.com'

const COMPONENTES = {
  forte: <strong />,
  conexoes: <Link to="https://myaccount.google.com/connections" className={ESTILO_DO_LINK} />,
  politica: <Link to="https://policies.google.com/privacy" className={ESTILO_DO_LINK} />,
  contato: <Link to={`mailto:${CONTATO}`} className={`break-words ${ESTILO_DO_LINK}`} />,
}

/** Um texto com negrito ou links no meio. */
const Trecho = ({ chave }: { chave: Extract<ParseKeys, `privacidade.${string}`> }) => (
  <Trans i18nKey={chave} values={{ email: CONTATO }} components={COMPONENTES} />
)

/** Aberta a todos. Mudou o que a API guarda ou por quanto tempo, mude também aqui. */
export function PaginaDePrivacidade() {
  useTitulo(t('privacidade.titulo'))
  return (
    <main className="mx-auto grid max-w-3xl gap-8 px-5 pt-6 pb-16 leading-relaxed">
      <header>
        <Link to="/" className="inline-block">
          <img src="/logo.svg" alt={t('geral.irAoInicio')} className="h-16" />
        </Link>
        <h1 className="mt-6">{t('privacidade.titulo')}</h1>
        <p className="mt-2 text-suave">{t('privacidade.atualizada')}</p>
      </header>

      <p>{t('privacidade.intro')}</p>

      <Secao titulo={t('privacidade.guardamos.titulo')}>
        <Lista>
          <li>
            <Trecho chave="privacidade.guardamos.conta" />
          </li>
          <li>
            <Trecho chave="privacidade.guardamos.imagem" />
          </li>
          <li>
            <Trecho chave="privacidade.guardamos.acessos" />
          </li>
          <li>
            <Trecho chave="privacidade.guardamos.cadastro" />
          </li>
          <li>
            <Trecho chave="privacidade.guardamos.senha" />
          </li>
          <li>
            <Trecho chave="privacidade.guardamos.relatorios" />
          </li>
          <li>
            <Trecho chave="privacidade.guardamos.operacao" />
          </li>
        </Lista>
        <p>
          <Trecho chave="privacidade.guardamos.visita" />
        </p>
      </Secao>

      <Secao titulo={t('privacidade.google.titulo')}>
        <p>{t('privacidade.google.recebemos')}</p>
        <p>
          <Trecho chave="privacidade.google.limites" />
        </p>
      </Secao>

      <Secao titulo={t('privacidade.terceiros.titulo')}>
        <p>{t('privacidade.terceiros.intro')}</p>
        <Lista>
          <li>
            <Trecho chave="privacidade.terceiros.vercel" />
          </li>
          <li>
            <Trecho chave="privacidade.terceiros.mongo" />
          </li>
          <li>
            <Trecho chave="privacidade.terceiros.google" />
          </li>
          <li>
            <Trecho chave="privacidade.terceiros.cloudamqp" />
          </li>
        </Lista>
      </Secao>

      <Secao titulo={t('privacidade.cookies.titulo')}>
        <p>{t('privacidade.cookies.uso')}</p>
        <p>
          <Trecho chave="privacidade.cookies.navegador" />
        </p>
      </Secao>

      <Secao titulo={t('privacidade.direitos.titulo')}>
        <p>
          <Trecho chave="privacidade.direitos.menu" />
        </p>
        <p>{t('privacidade.direitos.prazo')}</p>
        <p>
          <Trecho chave="privacidade.direitos.contato" />
        </p>
      </Secao>
      <SeletorDeIdioma lugar="rodape" />
    </main>
  )
}

function Secao({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section className="grid gap-3">
      <h2>{titulo}</h2>
      {children}
    </section>
  )
}

function Lista({ children }: { children: ReactNode }) {
  return <ul className="grid list-disc gap-2 ps-5">{children}</ul>
}
