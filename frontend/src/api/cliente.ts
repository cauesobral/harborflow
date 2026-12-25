import { t } from 'i18next'
import createClient from 'openapi-fetch'
import { idiomaAtual } from '@/idiomas'
import type { components, paths } from './tipos.gerados'

export const api = createClient<paths>({
  baseUrl: window.location.origin,
  // Lido a cada pedido, para que os testes possam substituir o fetch
  fetch: (pedido) => globalThis.fetch(pedido),
})

// A API responde os erros no idioma da tela, e não no do navegador
api.use({
  onRequest: ({ request }) => request.headers.set('Accept-Language', idiomaAtual()),
})

type Esquemas = components['schemas']
export type Usuario = Esquemas['UsuarioSaida']
/** Quem está conectado, com o que só interessa à própria pessoa. */
export type Conta = Esquemas['ContaSaida']
export type Porto = Esquemas['PortoSaida']
export type Painel = Esquemas['PainelSaida']
export type Impedimento = Esquemas['Impedimento']
export type EscalaNaFila = Esquemas['EscalaNaFila']
export type Escala = Esquemas['EscalaSaida']
/** Os navios dos dados abertos podem não ter carga nem berço. */
export type EscalaDoHistorico = Esquemas['EscalaDoHistorico']
export type OpcoesDoHistorico = Esquemas['OpcoesDoHistorico']
export type Cobertura = Esquemas['CoberturaSaida']
export type EscalaAtracada = Esquemas['EscalaAtracada']
export type Berco = Esquemas['BercoComEscala']
export type Situacao = Esquemas['SituacaoDaEscala']
export type TipoCarga = Esquemas['TipoCarga']
export type TipoDeAtracacao = Esquemas['TipoDeAtracacao']
export type Anuente = Esquemas['Anuente']
export type Politica = Esquemas['NomeDaPolitica']
export type MotivoDaParada = Esquemas['MotivoDaParada']
export type Plano = Esquemas['PlanoSaida']
export type Simulacao = Esquemas['SimulacaoSaida']
export type Cenario = Esquemas['CenarioSaida']
export type Evento = Esquemas['Evento']
export type Alertas = Esquemas['AlertasSaida']
export type Relatorio = Esquemas['RelatorioSaida']
export type Perfil = Esquemas['Perfil']
export type Acesso = Esquemas['AcessoSaida']

export class ErroDaApi extends Error {
  readonly status: number

  constructor(status: number, mensagem: string) {
    super(mensagem)
    this.name = 'ErroDaApi'
    this.status = status
  }
}

/** Devolve o corpo da resposta ou lança um `ErroDaApi` com texto que pode ir para a tela. */
export async function ler<T>(
  pedido: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  let resposta: Awaited<typeof pedido>
  try {
    resposta = await pedido
  } catch {
    throw new ErroDaApi(0, t('erros.semConexao'))
  }
  if (!resposta.response.ok) {
    throw new ErroDaApi(resposta.response.status, mensagemDe(resposta.error))
  }
  return resposta.data as T
}

function mensagemDe(erro: unknown): string {
  if (erro && typeof erro === 'object' && 'detail' in erro) {
    if (typeof erro.detail === 'string') return erro.detail
    if (Array.isArray(erro.detail)) return t('erros.dadosRecusados')
  }
  return t('erros.semResposta')
}
