import type { ReactNode } from 'react'
import type { Idioma } from '.'

/** Desenhadas aqui porque o Windows não mostra emojis de bandeiras. */
const BANDEIRAS: Record<Idioma, ReactNode> = {
  'pt-BR': (
    <>
      <path fill="#009739" d="M0 0h30v20H0z" />
      <path fill="#fedd00" d="m15 2 12 8-12 8L3 10z" />
      <circle cx="15" cy="10" r="4.5" fill="#012169" />
      <path fill="none" stroke="#fff" d="M10.8 8.9q5-.7 8.2 3" />
    </>
  ),
  en: (
    <>
      <path fill="#012169" d="M0 0h30v20H0z" />
      <path stroke="#fff" strokeWidth="4" d="m0 0 30 20M30 0 0 20" />
      <path stroke="#c8102e" strokeWidth="1.5" d="m0 0 30 20M30 0 0 20" />
      <path stroke="#fff" strokeWidth="6.5" d="M15 0v20M0 10h30" />
      <path stroke="#c8102e" strokeWidth="4" d="M15 0v20M0 10h30" />
    </>
  ),
  es: (
    <>
      <path fill="#aa151b" d="M0 0h30v20H0z" />
      <path fill="#f1bf00" d="M0 5h30v10H0z" />
    </>
  ),
  'zh-CN': (
    <>
      <path fill="#ee1c25" d="M0 0h30v20H0z" />
      <path
        fill="#ffff00"
        d="M5.0 2.0L5.7 4.1L7.9 4.1L6.1 5.4L6.8 7.4L5.0 6.1L3.2 7.4L3.9 5.4L2.1 4.1L4.3 4.1z"
      />
      <path
        fill="#ffff00"
        d="M9.1 2.6L9.6 2.0L9.2 1.3L9.9 1.6L10.4 1.0L10.4 1.8L11.1 2.1L10.3 2.3L10.2 3.1L9.8 2.4z"
      />
      <path
        fill="#ffff00"
        d="M10.9 4.2L11.6 3.8L11.5 3.0L12.1 3.6L12.8 3.2L12.4 3.9L13.0 4.5L12.2 4.4L11.8 5.1L11.7 4.3z"
      />
      <path
        fill="#ffff00"
        d="M10.9 6.7L11.7 6.7L12.0 5.9L12.2 6.7L13.0 6.6L12.4 7.1L12.7 7.9L12.0 7.4L11.4 7.9L11.6 7.1z"
      />
      <path
        fill="#ffff00"
        d="M9.1 8.3L9.9 8.6L10.4 8.0L10.4 8.8L11.1 9.1L10.3 9.3L10.3 10.1L9.9 9.4L9.1 9.6L9.6 9.0z"
      />
    </>
  ),
  // Emirados Árabes Unidos
  ar: (
    <>
      <path fill="#fff" d="M0 0h30v20H0z" />
      <path fill="#009739" d="M0 0h30v6.7H0z" />
      <path d="M0 13.3h30V20H0z" />
      <path fill="#ef3340" d="M0 0h7.5v20H0z" />
    </>
  ),
}

export function Bandeira({ idioma }: { idioma: Idioma }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 30 20"
      className="h-5 w-7.5 shrink-0 rounded-xs ring-1 ring-linha"
    >
      {BANDEIRAS[idioma]}
    </svg>
  )
}
