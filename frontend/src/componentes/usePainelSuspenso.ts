import { type KeyboardEvent, useEffect, useRef, useState } from 'react'

/** Abre e fecha uma caixa ligada a um botão: Esc e qualquer ação fora dela a fecham. */
export function usePainelSuspenso<Raiz extends HTMLElement>() {
  const raiz = useRef<Raiz>(null)
  const botao = useRef<HTMLButtonElement>(null)
  const [aberto, setAberto] = useState(false)

  useEffect(() => {
    if (!aberto) return
    const fecharFora = (evento: Event) => {
      if (!raiz.current?.contains(evento.target as Node)) setAberto(false)
    }
    // O foco cobre quem sai com o Tab; o toque, quem clica em uma área sem foco
    document.addEventListener('pointerdown', fecharFora)
    document.addEventListener('focusin', fecharFora)
    return () => {
      document.removeEventListener('pointerdown', fecharFora)
      document.removeEventListener('focusin', fecharFora)
    }
  }, [aberto])

  function aoTeclar(evento: KeyboardEvent) {
    if (evento.key !== 'Escape' || !aberto) return
    setAberto(false)
    botao.current?.focus()
  }

  return { raiz, botao, aberto, setAberto, aoTeclar }
}
