import type portugues from './pt-BR.json'

/** O português define os labels que existem: uma chave errada não passa pelo TypeScript. */
declare module 'i18next' {
  interface CustomTypeOptions {
    resources: { translation: typeof portugues }
  }
}
