import i18next from 'i18next'
import { initReactI18next } from 'react-i18next'
import portugues from './pt-BR.json'

/** O código também é o nome do arquivo de textos e o `lang` da página. */
export type Idioma = 'pt-BR' | 'en' | 'es' | 'zh-CN' | 'ar'

type Textos = { default: object }

/** `formato` rege datas e números: o inglês britânico põe o dia antes do mês, como o português. */
export const IDIOMAS: Record<
  Idioma,
  { nome: string; formato: string; baixar?: () => Promise<Textos> }
> = {
  'pt-BR': { nome: 'Português', formato: 'pt-BR' },
  en: { nome: 'English', formato: 'en-GB', baixar: () => import('./en.json') },
  es: { nome: 'Español', formato: 'es-ES', baixar: () => import('./es.json') },
  'zh-CN': { nome: '中文', formato: 'zh-CN', baixar: () => import('./zh-CN.json') },
  // Nos Emirados, os algarismos são os do português. Em 24 horas, porque a letra que marca
  // a tarde é a mesma que abrevia metro
  ar: { nome: 'العربية', formato: 'ar-AE-u-hc-h23', baixar: () => import('./ar.json') },
}

const PADRAO: Idioma = 'pt-BR'
const CHAVE = 'idioma'

void i18next.use(initReactI18next).init({
  lng: PADRAO,
  fallbackLng: PADRAO,
  resources: { [PADRAO]: { translation: portugues } },
  initAsync: false,
  // O React já escapa o que vai para a tela
  interpolation: { escapeValue: false },
})

export const idiomaAtual = () => i18next.language as Idioma
export const formatoAtual = () => IDIOMAS[idiomaAtual()].formato

/** Os outros idiomas só são baixados por quem os escolhe. */
export async function usarIdioma(idioma: Idioma): Promise<void> {
  const { baixar } = IDIOMAS[idioma]
  if (baixar && !i18next.hasResourceBundle(idioma, 'translation')) {
    i18next.addResourceBundle(idioma, 'translation', (await baixar()).default)
  }
  await i18next.changeLanguage(idioma)
  // Os leitores de tela e a escolha da fonte dos ideogramas dependem dele
  document.documentElement.lang = idioma
  // O árabe se lê da direita para a esquerda, e a página inteira se inverte
  document.documentElement.dir = i18next.dir(idioma)
}

export async function escolherIdioma(idioma: Idioma): Promise<void> {
  await usarIdioma(idioma)
  try {
    localStorage.setItem(CHAVE, idioma)
  } catch {
    // Bloqueado pelo navegador: a escolha vale só até recarregar a página
  }
}

/** O idioma da última visita. Se não der para baixá-lo, o site abre em português. */
export async function retomarIdioma(): Promise<void> {
  try {
    const guardado = localStorage.getItem(CHAVE)
    if (guardado && Object.hasOwn(IDIOMAS, guardado)) await usarIdioma(guardado as Idioma)
  } catch {
    await usarIdioma(PADRAO)
  }
}

/** Refaz os formatadores de datas e números só quando o idioma muda. */
export function porIdioma<T>(criar: (formato: string) => T): () => T {
  let guardado: { formato: string; valor: T } | undefined
  return () => {
    const formato = formatoAtual()
    if (guardado?.formato !== formato) guardado = { formato, valor: criar(formato) }
    return guardado.valor
  }
}
