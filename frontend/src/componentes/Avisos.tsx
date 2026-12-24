import { createContext, type ReactNode, use, useCallback, useEffect, useState } from 'react'

const DURACAO_MS = 5000
const Contexto = createContext<(texto: string) => void>(() => {})

/** Mostra uma confirmação curta no rodapé, também lida por leitores de tela. */
export const useAvisar = () => use(Contexto)

export function ProvedorDeAvisos({ children }: { children: ReactNode }) {
  const [aviso, setAviso] = useState<{ texto: string } | null>(null)
  const avisar = useCallback((texto: string) => setAviso({ texto }), [])

  useEffect(() => {
    if (!aviso) return
    const espera = setTimeout(() => setAviso(null), DURACAO_MS)
    return () => clearTimeout(espera)
  }, [aviso])

  return (
    <Contexto value={avisar}>
      {children}
      <div role="status" className="pointer-events-none fixed inset-x-4 bottom-5 z-10 text-center">
        {aviso && (
          <span className="inline-block rounded-md bg-marrom px-5 py-3 font-medium text-white">
            {aviso.texto}
          </span>
        )}
      </div>
    </Contexto>
  )
}
