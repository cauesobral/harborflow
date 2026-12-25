import { type RefObject, useEffect, useState } from 'react'

export type Visao = 'desenho' | 'grade'

const CHAVE = 'visao-do-cais'

/** Fica no navegador, e não na conta: os visitantes da demonstração usam a mesma. */
export function useVisaoDoCais() {
  const [visao, setVisao] = useState<Visao>(carregar)
  const escolher = (nova: Visao) => {
    setVisao(nova)
    try {
      localStorage.setItem(CHAVE, nova)
    } catch {
      // Bloqueado pelo navegador: vale só até recarregar a página
    }
  }
  return [visao, escolher] as const
}

function carregar(): Visao {
  try {
    return localStorage.getItem(CHAVE) === 'grade' ? 'grade' : 'desenho'
  } catch {
    return 'desenho'
  }
}

/** Quais itens aparecem inteiros em uma área que rola para o lado, com todos da mesma largura. */
export function useFaixaVisivel(area: RefObject<HTMLElement | null>, total: number, visao: Visao) {
  const [faixa, setFaixa] = useState({ rola: false, primeiro: 1, ultimo: total })

  // biome-ignore lint/correctness/useExhaustiveDependencies: a área só existe no desenho
  useEffect(() => {
    const elemento = area.current
    if (!elemento) return
    const medir = () => {
      const { clientWidth, scrollWidth } = elemento
      // Nos idiomas da direita para a esquerda, a posição é negativa
      const rolado = Math.abs(elemento.scrollLeft)
      const largura = scrollWidth / total
      // Meio pixel de folga: o navegador arredonda a posição da rolagem
      const primeiro = Math.ceil((rolado - 0.5) / largura) + 1
      const ultimo = Math.floor((rolado + clientWidth + 0.5) / largura)
      setFaixa({
        rola: scrollWidth > clientWidth + 1,
        primeiro: Math.min(primeiro, total),
        ultimo: Math.min(Math.max(ultimo, primeiro), total),
      })
    }
    medir()
    const observador = new ResizeObserver(medir)
    observador.observe(elemento)
    elemento.addEventListener('scroll', medir, { passive: true })
    return () => {
      observador.disconnect()
      elemento.removeEventListener('scroll', medir)
    }
  }, [area, total, visao])

  return faixa
}
