import { t } from 'i18next'
import { useId, useState } from 'react'
import { MarcarOpcao } from './Campo'
import { usePainelSuspenso } from './usePainelSuspenso'

export type Opcao = { valor: string; nome: string }

type Props = {
  rotulo: string
  opcoes: Opcao[]
  escolhidas: string[]
  aoMudar: (escolhidas: string[]) => void
}

/** A partir daqui a lista ganha um campo de busca. */
const MUITAS_OPCOES = 8
/** O histórico tem milhares de navios, e desenhar todos travaria a lista. */
const VISIVEIS_MAX = 100

/** Combo em que dá para marcar várias opções. Nenhuma marcada significa todas. */
export function SelecaoMultipla({ rotulo, opcoes, escolhidas, aoMudar }: Props) {
  const id = useId()
  const { raiz, botao, aberto, setAberto } = usePainelSuspenso<HTMLDivElement>()
  const [busca, setBusca] = useState('')

  const encontradas = opcoes.filter(({ nome }) => semAcento(nome).includes(semAcento(busca)))
  const visiveis = encontradas.slice(0, VISIVEIS_MAX)

  function alternar(valor: string) {
    aoMudar(
      escolhidas.includes(valor) ? escolhidas.filter((v) => v !== valor) : [...escolhidas, valor],
    )
  }

  return (
    <div ref={raiz} className="relative grid content-start gap-1">
      <span id={`${id}-rotulo`} className="font-medium">
        {rotulo}
      </span>
      <button
        ref={botao}
        id={`${id}-botao`}
        type="button"
        aria-expanded={aberto}
        aria-controls={aberto ? `${id}-lista` : undefined}
        aria-labelledby={`${id}-rotulo ${id}-botao`}
        onClick={() => {
          setBusca('')
          setAberto(!aberto)
        }}
        className="flex min-h-11 w-full items-center justify-between gap-2 rounded-md border-[1.5px] border-suave bg-white px-3 py-2 text-start"
      >
        <span className="truncate">{resumo(opcoes, escolhidas)}</span>
        <svg
          aria-hidden="true"
          viewBox="0 0 12 8"
          className={`h-2 w-3 shrink-0 fill-none stroke-2 stroke-current ${aberto ? 'rotate-180' : ''}`}
        >
          <path d="m1 1 5 5 5-5" />
        </svg>
      </button>
      {aberto && (
        <fieldset
          id={`${id}-lista`}
          aria-labelledby={`${id}-rotulo`}
          className="absolute top-full z-10 mt-1 w-full min-w-56 rounded-md border border-linha bg-white p-3 shadow-lg"
        >
          {opcoes.length > MUITAS_OPCOES && (
            <input
              type="search"
              aria-label={t('selecao.buscarEm', { rotulo })}
              placeholder={t('selecao.buscar')}
              value={busca}
              onChange={(e) => setBusca(e.target.value)}
              className="mb-2 min-h-10 w-full rounded-md border border-suave px-3 placeholder:text-suave"
            />
          )}
          <div className="max-h-64 overflow-y-auto p-1">
            {visiveis.map(({ valor, nome }) => (
              <MarcarOpcao
                key={valor}
                rotulo={nome}
                checked={escolhidas.includes(valor)}
                onChange={() => alternar(valor)}
              />
            ))}
            {visiveis.length === 0 && <p className="text-suave">{t('selecao.nenhuma')}</p>}
            {encontradas.length > visiveis.length && (
              <p className="text-sm text-suave">
                {t('selecao.mais', { total: encontradas.length - visiveis.length })}
              </p>
            )}
          </div>
        </fieldset>
      )}
    </div>
  )
}

function resumo(opcoes: Opcao[], escolhidas: string[]): string {
  if (escolhidas.length === 0) return t('geral.todos')
  const selecionados = t('selecao.selecionados', { count: escolhidas.length })
  if (escolhidas.length > 1) return selecionados

  return opcoes.find(({ valor }) => valor === escolhidas[0])?.nome ?? selecionados
}

const semAcento = (texto: string) =>
  texto
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()
