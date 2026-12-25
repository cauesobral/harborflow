import { HttpResponse, http } from 'msw'
import { setupServer } from 'msw/node'
import type { Anuente, Conta, EscalaNaFila, Painel, Porto } from '@/api/cliente'

export const API = `${window.location.origin}/api/v1`

export const marina: Conta = {
  id: 'u1',
  nome_usuario: 'marina',
  perfil: 'OPERADOR',
  email: null,
  porto_id: 'santos',
  ativo: true,
  criado_em: '2026-12-01T12:00:00Z',
  tem_senha: true,
  foto_em: null,
}
export const admin: Conta = { ...marina, nome_usuario: 'admin', perfil: 'ADMINISTRADOR' }

export const visitante: Conta = {
  ...marina,
  nome_usuario: 'visitante',
  perfil: 'VISITANTE',
  porto_id: null,
}

export const santos: Porto = {
  id: 'santos',
  nome: 'Porto de Santos',
  latitude: -23.95,
  longitude: -46.3,
  profundidade_canal_m: 15,
  limites: { vento_critico_ms: 15.4, chuva_critica_mm: 0.5, mare_minima_m: 1 },
  politica_padrao: 'TIPO_DE_ATRACACAO',
}

const TODAS: Anuente[] = [
  'ANVISA',
  'AUTORIDADE_PORTUARIA',
  'MARINHA',
  'POLICIA_FEDERAL',
  'RECEITA_FEDERAL',
  'VIGIAGRO',
]

const SEM_TEMPOS = {
  espera_para_atracar_h: null,
  espera_para_operar_h: null,
  operacao_h: null,
  espera_para_sair_h: null,
  atracado_h: null,
  estadia_h: null,
}

export const SEM_COBERTURA = {
  historico_de: null,
  historico_ate: null,
  acompanhado_desde: null,
}

export function escala(nome: string, campos: Partial<EscalaNaFila> = {}): EscalaNaFila {
  return {
    id: nome,
    navio: { nome, comprimento_m: 200, capacidade: 50_000 },
    carga: { tipo: 'GRANEL_SOLIDO', volume: 4000, origem: 'Santos', destino: 'Roterdã' },
    calado_m: 12,
    tipo_de_atracacao: 'SEQUENCIAL',
    anuencias: TODAS,
    anuencias_pendentes: [],
    exige_motivo_em: [],
    chegou_em: '2026-12-24T12:00:00Z',
    situacao: 'NA_FILA',
    atracacao: null,
    atracacoes_anteriores: [],
    produtividade: null,
    manobra_minima: { praticos: 1, rebocadores: null },
    registros: [],
    proximos_eventos: ['ATRACACAO'],
    tempos: SEM_TEMPOS,
    volume_estimado: false,
    a_completar: false,
    atraso_da_chegada_h: null,
    anuncio: null,
    risco: 'NORMAL',
    bloqueios: [],
    cabe_no_porto: true,
    bercos_livres: ['b1', 'b2'],
    tempo_estimado_h: 2,
    ...campos,
  }
}

export function painel(campos: Partial<Painel> = {}): Painel {
  const berco = {
    comprimento_max_m: 300,
    tipos_carga: ['GRANEL_SOLIDO' as const],
    pranchas_minimas: {},
    em_manutencao: false,
    escala: null,
  }
  return {
    porto: santos,
    clima: {
      vento_ms: 3,
      chuva_mm: 0,
      cargas_paradas: [],
      nivel: 'BAIXO',
      obtido_em: '2026-12-24T12:00:00Z',
    },
    mare: {
      altura_m: 1.5,
      profundidade_disponivel_m: 16.5,
      calado_maximo_m: 15,
      nivel: 'BAIXO',
      obtido_em: '2026-12-24T12:00:00Z',
    },
    esperadas: [],
    fila: [escala('Aurora')],
    bercos: [
      { id: 'b1', identificador: 'B1', ...berco },
      { id: 'b2', identificador: 'B2', ...berco },
    ],
    sugestao: {
      escala_id: 'Aurora',
      navio: 'Aurora',
      berco_id: 'b1',
      berco: 'B1',
      politica: 'TIPO_DE_ATRACACAO',
    },
    sem_sugestao: null,
    ...campos,
  }
}

/** API falsa: cada teste troca só as respostas que importam para ele. */
export const servidor = setupServer(
  http.get(`${API}/sessao`, () => HttpResponse.json(marina)),
  http.get(`${API}/contas/opcoes`, () =>
    HttpResponse.json({
      recaptcha_chave: null,
      google_cliente_id: null,
      cadastro: false,
      recuperacao: false,
    }),
  ),
  http.post(`${API}/contas/nova-senha/conferencia`, () => new HttpResponse(null, { status: 204 })),
  http.get(`${API}/portos`, () => HttpResponse.json([santos])),
  http.get(`${API}/relatorios`, () => HttpResponse.json({ disponivel: false, relatorios: [] })),
  http.get(`${API}/portos/santos/alertas`, () =>
    HttpResponse.json({ conflitos: [], calados: [], chegadas: [] }),
  ),
  http.post(`${API}/portos/santos/importacao`, () =>
    HttpResponse.json({ disponivel: false, atualizada_em: null, importou: false, falhou: false }),
  ),
  http.get(`${API}/portos/santos/painel`, () => HttpResponse.json(painel())),
)
