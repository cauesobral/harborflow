import { t } from 'i18next'
import type { ReactNode } from 'react'
import type { EscalaDoHistorico } from '@/api/cliente'
import { Botao } from '@/componentes/Botao'
import { Detalhe } from '@/componentes/Detalhe'
import {
  comprimento,
  duracao,
  metros,
  momentoOuNada,
  naoInformado,
  nomeDaCarga,
  nomeDaPolitica,
  volume,
} from '@/componentes/formatos'
import { Tabela } from '@/componentes/Tabela'
import { atracou } from '@/funcionalidades/movimentacao/atracou'
import { nomeDaSituacao, type SituacaoNoHistorico } from './filtros'

export function Grade({
  escalas,
  aoAbrir,
}: {
  escalas: EscalaDoHistorico[]
  aoAbrir: (escala: EscalaDoHistorico) => void
}) {
  return (
    <Tabela
      larga
      legenda={t('historico.legenda')}
      itens={escalas}
      chave={(escala) => escala.id}
      colunas={[
        {
          nome: t('geral.navio'),
          valor: ({ navio, calado_m }) => (
            <ComDetalhe
              detalhe={[
                navio.imo && `IMO ${navio.imo}`,
                navio.comprimento_m && comprimento(navio.comprimento_m),
                calado_m && t('historico.calado', { calado: metros(calado_m) }),
              ]
                .filter(Boolean)
                .join(t('geral.virgula'))}
            >
              {navio.nome}
            </ComDetalhe>
          ),
        },
        {
          nome: t('historico.status'),
          valor: (e) => <Status situacao={e.situacao as SituacaoNoHistorico} />,
        },
        {
          nome: t('geral.carga'),
          valor: ({ carga, volume_estimado }) =>
            carga.tipo && carga.volume !== null ? (
              <ComDetalhe detalhe={volume(carga.volume, carga.tipo, volume_estimado)}>
                {nomeDaCarga(carga.tipo)}
              </ComDetalhe>
            ) : (
              naoInformado()
            ),
        },
        {
          nome: t('geral.berco'),
          valor: (e) =>
            bercos(e) && (
              <ComDetalhe
                detalhe={
                  e.atracacao?.politica
                    ? nomeDaPolitica(e.atracacao.politica)
                    : e.atracacao?.operador_id
                      ? t('historico.escolhaManual')
                      : e.do_historico
                        ? t('historico.dadosAbertos')
                        : t('historico.informadoPeloPorto')
                }
              >
                {bercos(e)}
              </ComDetalhe>
            ),
        },
        { nome: t('geral.chegou'), valor: (e) => momentoOuNada(e.chegou_em ?? null) },
        {
          nome: t('geral.atracou'),
          valor: atracou,
        },
        {
          nome: t('historico.saiu'),
          valor: (e) => e.situacao === 'CONCLUIDA' && momentoOuNada(e.atracacao?.fim ?? null),
        },
        {
          nome: t('historico.espera'),
          valor: (e) => tempo(e.tempos.espera_para_atracar_h, !!e.atracacao),
        },
        {
          nome: t('historico.tempoAtracado'),
          valor: (e) => tempo(e.tempos.atracado_h, e.situacao === 'CONCLUIDA'),
        },
      ]}
      acoes={(e) => (
        <Botao
          variante="secundario"
          tamanho="pequeno"
          aria-label={t('geral.diarioDe', { nome: e.navio.nome })}
          onClick={() => aoAbrir(e)}
        >
          {t('geral.diario')}
        </Botao>
      )}
    />
  )
}

function ComDetalhe({ detalhe, children }: { detalhe: string; children: ReactNode }) {
  return (
    <>
      {children}
      <Detalhe>{detalhe}</Detalhe>
    </>
  )
}

const CORES: Record<SituacaoNoHistorico, string> = {
  NA_FILA: 'bg-creme ring-1 ring-inset ring-leito',
  ATRACADA: 'bg-agua',
  CONCLUIDA: 'ring-1 ring-inset ring-suave',
  CANCELADA: 'text-erro ring-1 ring-inset ring-erro',
}

function Status({ situacao }: { situacao: SituacaoNoHistorico }) {
  return (
    <span
      className={`inline-block whitespace-nowrap rounded-full px-2.5 py-0.5 font-medium text-sm ${CORES[situacao]}`}
    >
      {nomeDaSituacao(situacao)}
    </span>
  )
}

/** Vazio enquanto a etapa não termina. Depois disso, falta um horário que ninguém informou. */
const tempo = (horas: number | null, terminou: boolean) =>
  horas === null ? terminou && naoInformado() : duracao(horas)

/** Os berços por onde o navio passou, em ordem. */
function bercos({ atracacoes_anteriores, atracacao }: EscalaDoHistorico): string {
  return [...atracacoes_anteriores, ...(atracacao ? [atracacao] : [])]
    .map((passagem) => passagem.berco_identificador ?? naoInformado())
    .join(`${t('historico.depois')} `)
}
