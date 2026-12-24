import { useEffect, useId, useRef, useState } from 'react'
import { MarcarOpcao } from './Campo'

export type Opcao = { valor: string; nome: string }

type Props = {
  rotulo: string
  opcoes: Opcao[]
  escolhidas: string[]
  aoMudar: (escolhidas: string[]) => void
}

/** A partir daqui a lista ganha um campo de busca. */
const MUITAS_OPCOES = 8

/** Combo em que dá para marcar várias opções. Nenhuma marcada significa todas. */
export function SelecaoMultipla({ rotulo, opcoes, escolhidas, aoMudar }: Props) {
  const id = useId()
  const raiz = useRef<HTMLDivElement>(null)
  const botao = useRef<HTMLButtonElement>(null)
  const [aberta, setAberta] = useState(false)
  const [busca, setBusca] = useState('')

  useEffect(() => {
    if (!aberta) return
    const fecharFora = (evento: Event) => {
      if (!raiz.current?.contains(evento.target as Node)) setAberta(false)
    }
    // O foco cobre quem sai com o Tab; o toque, quem clica em uma área sem foco
    document.addEventListener('pointerdown', fecharFora)
    document.addEventListener('focusin', fecharFora)
    return () => {
      document.removeEventListener('pointerdown', fecharFora)
      document.removeEventListener('focusin', fecharFora)
    }
  }, [aberta])

  const visiveis = opcoes.filter(({ nome }) => semAcento(nome).includes(semAcento(busca)))

  function alternar(valor: string) {
    aoMudar(
      escolhidas.includes(valor) ? escolhidas.filter((v) => v !== valor) : [...escolhidas, valor],
    )
  }

  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: só fecha a lista com Esc, vindo dos campos de dentro
    <div
      ref={raiz}
      className="relative grid content-start gap-1"
      onKeyDown={(evento) => {
        if (evento.key !== 'Escape' || !aberta) return
        setAberta(false)
        botao.current?.focus()
      }}
    >
      <span id={`${id}-rotulo`} className="font-medium">
        {rotulo}
      </span>
      <button
        ref={botao}
        id={`${id}-botao`}
        type="button"
        aria-expanded={aberta}
        aria-controls={aberta ? `${id}-lista` : undefined}
        aria-labelledby={`${id}-rotulo ${id}-botao`}
        onClick={() => {
          setBusca('')
          setAberta(!aberta)
        }}
        className="flex min-h-11 w-full items-center justify-between gap-2 rounded-md border-[1.5px] border-suave bg-white px-3 py-2 text-left"
      >
        <span className="truncate">{resumo(opcoes, escolhidas)}</span>
        <svg
          aria-hidden="true"
          viewBox="0 0 12 8"
          className={`h-2 w-3 shrink-0 fill-none stroke-2 stroke-current ${aberta ? 'rotate-180' : ''}`}
        >
          <path d="m1 1 5 5 5-5" />
        </svg>
      </button>
      {aberta && (
        <fieldset
          id={`${id}-lista`}
          aria-labelledby={`${id}-rotulo`}
          className="absolute top-full z-10 mt-1 w-full min-w-56 rounded-md border border-linha bg-white p-3 shadow-lg"
        >
          {opcoes.length > MUITAS_OPCOES && (
            <input
              type="search"
              aria-label={`Buscar em ${rotulo}`}
              placeholder="Buscar"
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
            {visiveis.length === 0 && <p className="text-suave">Nenhuma opção.</p>}
          </div>
        </fieldset>
      )}
    </div>
  )
}

function resumo(opcoes: Opcao[], escolhidas: string[]): string {
  if (escolhidas.length === 0) return 'Todos'
  if (escolhidas.length > 1) return `${escolhidas.length} selecionados`
  return opcoes.find(({ valor }) => valor === escolhidas[0])?.nome ?? '1 selecionado'
}

const semAcento = (texto: string) =>
  texto
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()
