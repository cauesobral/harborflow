import { t } from 'i18next'
import { useId, useState } from 'react'
import { Link } from 'react-router'
import type { Conta } from '@/api/cliente'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Dialogo } from '@/componentes/Dialogo'
import { usePainelSuspenso } from '@/componentes/usePainelSuspenso'
import { useSair } from '@/funcionalidades/sessao/sessao'
import { Avatar } from './Avatar'
import { ContaDaDemonstracao } from './ContaDaDemonstracao'
import { DialogoDaFoto } from './DialogoDaFoto'
import { DialogoDeExclusao } from './DialogoDeExclusao'

const ITEM =
  'flex min-h-11 w-full items-center rounded-md px-3 text-left font-medium hover:bg-creme disabled:opacity-50'

/** Aberto ao clicar na imagem ou no nome de quem está conectado. */
export function MenuDaConta({ conta }: { conta: Conta }) {
  const id = useId()
  const { raiz, botao, aberto, setAberto } = usePainelSuspenso<HTMLDivElement>()
  const [janela, setJanela] = useState<'foto' | 'exclusao' | null>(null)
  const sair = useSair()
  const avisar = useAvisar()

  const abrirJanela = (nome: 'foto' | 'exclusao') => {
    // Ao fechar, a janela devolve o foco a quem o tinha: o item já não existe, o botão sim
    botao.current?.focus()
    setAberto(false)
    setJanela(nome)
  }
  const fecharJanela = () => setJanela(null)

  return (
    <div ref={raiz} className="relative">
      <button
        ref={botao}
        type="button"
        aria-expanded={aberto}
        aria-controls={aberto ? id : undefined}
        onClick={() => setAberto(!aberto)}
        className="flex min-h-11 items-center gap-2 rounded-md px-1.5 text-tinta hover:bg-creme"
      >
        <Avatar conta={conta} />
        {/* No celular, o nome fica só para leitores de tela */}
        <span className="sr-only sm:not-sr-only">
          <span className="sr-only">{t('conta.contaDe')}</span>{' '}
          <span className="block max-w-40 truncate xl:max-2xl:max-w-16">{conta.nome_usuario}</span>
        </span>
        <svg
          aria-hidden="true"
          viewBox="0 0 12 8"
          className="hidden w-3 fill-none sm:block stroke-2 stroke-current"
        >
          <path strokeLinecap="round" strokeLinejoin="round" d="m1.5 1.5 4.5 4.5 4.5-4.5" />
        </svg>
      </button>
      {aberto && (
        <section
          id={id}
          aria-label={t('conta.opcoes')}
          className="fixed inset-x-4 z-20 mt-1 rounded-md border border-linha bg-white p-2 text-tinta shadow-lg sm:absolute sm:inset-x-auto sm:right-0 sm:w-72"
        >
          <div className="mb-1 border-linha border-b px-3 pt-1 pb-2">
            <p className="break-words font-semibold">{conta.nome_usuario}</p>
            {conta.email && <p className="break-words text-sm text-suave">{conta.email}</p>}
          </div>
          <ul>
            <li>
              <button type="button" className={ITEM} onClick={() => abrirJanela('foto')}>
                {t('conta.alterarImagem')}
              </button>
            </li>
            <li>
              <Link to="configuracoes" className={ITEM} onClick={() => setAberto(false)}>
                {t('conta.configuracoes')}
              </Link>
            </li>
            <li>
              <Link to="/privacidade" className={ITEM}>
                {t('conta.termos')}
              </Link>
            </li>
            <li>
              <button
                type="button"
                className={`${ITEM} text-erro`}
                onClick={() => abrirJanela('exclusao')}
              >
                {t('conta.excluirMinha')}
              </button>
            </li>
            <li className="mt-1 border-linha border-t pt-1">
              <button
                type="button"
                className={ITEM}
                disabled={sair.isPending}
                onClick={() => sair.mutate(undefined, { onError: (erro) => avisar(erro.message) })}
              >
                {t('conta.sair')}
              </button>
            </li>
          </ul>
        </section>
      )}
      {janela && conta.perfil === 'VISITANTE' && (
        <Dialogo titulo={t('conta.contaDaDemonstracao')} aoFechar={fecharJanela}>
          <ContaDaDemonstracao />
          <Botao variante="secundario" className="mt-4 ml-3" onClick={fecharJanela}>
            {t('geral.voltar')}
          </Botao>
        </Dialogo>
      )}
      {janela === 'foto' && conta.perfil !== 'VISITANTE' && (
        <DialogoDaFoto conta={conta} aoFechar={fecharJanela} />
      )}
      {janela === 'exclusao' && conta.perfil !== 'VISITANTE' && (
        <DialogoDeExclusao conta={conta} aoFechar={fecharJanela} />
      )}
    </div>
  )
}
