import { t } from 'i18next'
import { type ReactNode, useState } from 'react'
import type { Escala } from '@/api/cliente'
import { usePodeOperar, usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Detalhe } from '@/componentes/Detalhe'
import { Confirmacao } from '@/componentes/Dialogo'
import { Consulta, Vazio } from '@/componentes/Estados'
import {
  ANUENTES,
  comprimento,
  metros,
  momento,
  nomeDaCarga,
  nomeDoTipoDeAtracacao,
  volume,
} from '@/componentes/formatos'
import { ListaPorSituacao } from '@/componentes/ListaPorSituacao'
import { Pagina } from '@/componentes/Pagina'
import { Tabela } from '@/componentes/Tabela'
import { EstadoDaImportacao } from '@/funcionalidades/importacao/EstadoDaImportacao'
import { usePainel } from '@/funcionalidades/movimentacao/consultas'
import { Atraso } from './Atraso'
import { useCancelarEscala } from './consultas'
import { FormularioDeNavio } from './FormularioDeNavio'

type Janela = { tipo: 'incluir' } | { tipo: 'editar' | 'cancelar'; escala: Escala }

export function PaginaDeNavios() {
  const { porto } = usePorto()
  const podeOperar = usePodeOperar()
  const avisar = useAvisar()
  const painel = usePainel(porto.id)
  const cancelar = useCancelarEscala(porto.id)
  const [janela, setJanela] = useState<Janela | null>(null)

  const acoes = podeOperar
    ? (escala: Escala) => (
        <>
          <Botao
            variante="secundario"
            tamanho="pequeno"
            aria-label={t('geral.editarItem', { nome: escala.navio.nome })}
            onClick={() => setJanela({ tipo: 'editar', escala })}
          >
            {t('geral.editar')}
          </Botao>
          <Botao
            variante="secundario"
            tamanho="pequeno"
            aria-label={t('navios.cancelarNavio', { nome: escala.navio.nome })}
            onClick={() => {
              cancelar.reset()
              setJanela({ tipo: 'cancelar', escala })
            }}
          >
            {t('navios.cancelar')}
          </Botao>
        </>
      )
    : undefined

  const tabela = (legenda: string, itens: Escala[]) => (
    <Tabela
      legenda={legenda}
      itens={itens}
      chave={(escala) => escala.id}
      nomeDoItem={nomeDoNavio}
      colunas={[
        { nome: t('geral.navio'), valor: navio },
        { nome: t('geral.carga'), valor: carga, resumo: 'linha' },
        {
          nome: t('navios.mercadoria'),
          valor: (e) => e.anuncio?.mercadorias || t('geral.naoInformada'),
        },
        {
          nome: t('navios.destinoNoPortoTitulo'),
          valor: (e) => e.anuncio?.berco || t('geral.naoInformado'),
        },
        { nome: t('navios.calado'), valor: calado, resumo: 'lado' },
        { nome: t('eventos.CHEGADA.nome'), valor: chegada, resumo: 'lado' },
        { nome: t('navios.oQueFalta'), valor: oQueFalta },
      ]}
      acoes={acoes}
    />
  )

  return (
    <Pagina
      titulo={t('menu.navios')}
      descricao={t('navios.descricao')}
      acao={
        podeOperar && (
          <Botao onClick={() => setJanela({ tipo: 'incluir' })}>{t('navio.incluir')}</Botao>
        )
      }
    >
      <EstadoDaImportacao porto={porto} />
      <Consulta consulta={painel}>
        {({ fila, esperadas }) =>
          fila.length + esperadas.length === 0 ? (
            <Vazio>{t('navios.nenhum')}</Vazio>
          ) : (
            <ListaPorSituacao
              legenda={t('navios.situacoes')}
              nomeDoNavio={nomeDoNavio}
              situacoes={[
                {
                  id: 'fila',
                  nome: t('navios.naFila'),
                  itens: fila as Escala[],
                  vazio: t('navios.nenhumNaFila'),
                  tabela: (itens) => tabela(t('navios.naFilaLegenda'), itens),
                },
                {
                  id: 'esperados',
                  nome: t('movimentacao.esperados'),
                  itens: esperadas,
                  vazio: t('navios.nenhumEsperado'),
                  tabela: (itens) => tabela(t('navios.esperadosLegenda'), itens),
                },
              ]}
            />
          )
        }
      </Consulta>

      {(janela?.tipo === 'incluir' || janela?.tipo === 'editar') && (
        <FormularioDeNavio
          escala={janela.tipo === 'editar' ? janela.escala : undefined}
          aoFechar={() => setJanela(null)}
        />
      )}
      {janela?.tipo === 'cancelar' && (
        <Confirmacao
          titulo={t('navios.cancelarTitulo', { nome: janela.escala.navio.nome })}
          acao={t('navios.cancelarEscala')}
          perigo
          ocupado={cancelar.isPending}
          erro={cancelar.error?.message}
          aoFechar={() => setJanela(null)}
          aoConfirmar={() =>
            cancelar.mutate(janela.escala.id, {
              onSuccess: () => {
                setJanela(null)
                avisar(t('navios.cancelada', { nome: janela.escala.navio.nome }))
              },
            })
          }
        >
          {t('navios.cancelarAviso')}
        </Confirmacao>
      )}
    </Pagina>
  )
}

const nomeDoNavio = (escala: Escala) => escala.navio.nome

/** O que ainda impede o navio de atracar, por não ter sido informado ou liberado. */
function oQueFalta({ navio, calado_m, a_completar, anuencias }: Escala): string {
  const pendentes = ANUENTES.length - anuencias.length
  const faltas = [
    a_completar && !navio.capacidade && t('navios.capacidade'),
    a_completar && calado_m === null && t('navios.calado'),
    a_completar && navio.comprimento_m === null && t('navios.comprimento'),
    pendentes > 0 && t('navios.faltamAnuencias', { total: pendentes, todas: ANUENTES.length }),
  ].filter(Boolean)
  return faltas.join(t('geral.virgula')) || t('navios.nada')
}

function navio({ navio, tipo_de_atracacao }: Escala): ReactNode {
  return (
    <>
      {navio.nome}
      <span className="block font-normal text-sm text-suave max-md:group-not-data-aberta/linha:hidden">
        {navio.imo ? t('navios.imo', { numero: navio.imo }) : t('navios.semImo')},{' '}
        {navio.comprimento_m === null
          ? t('fila.semComprimento').toLowerCase()
          : comprimento(navio.comprimento_m)}
      </span>
      {tipo_de_atracacao !== 'SEQUENCIAL' && (
        <Detalhe>{nomeDoTipoDeAtracacao(tipo_de_atracacao)}</Detalhe>
      )}
    </>
  )
}

function calado({ calado_m, anuncio }: Escala): ReactNode {
  const informado = anuncio?.diferencas.calado_m
  return (
    <>
      {metros(calado_m)}
      {informado && <Detalhe>{t('navios.portoInforma', { valor: metros(informado) })}</Detalhe>}
    </>
  )
}

const descrever = (
  { tipo, volume: total }: Pick<Escala['carga'], 'tipo' | 'volume'>,
  estimado: boolean,
) => `${nomeDaCarga(tipo)}${t('geral.virgula')}${volume(total, tipo, estimado)}`

function carga({ carga, volume_estimado, anuncio }: Escala): ReactNode {
  const informada = anuncio?.diferencas.carga
  return (
    <>
      {descrever(carga, volume_estimado)}
      {carga.destino && <Detalhe>{t('navios.para', { destino: carga.destino })}</Detalhe>}
      {informada && (
        <Detalhe>
          {t('navios.portoInforma', { valor: descrever(informada, informada.volume_estimado) })}
        </Detalhe>
      )}
    </>
  )
}

function chegada(escala: Escala): ReactNode {
  const { situacao, chegou_em, chegada_prevista, anuncio } = escala
  if (chegou_em) return momento(chegou_em)
  if (situacao !== 'ESPERADA') return t('geral.naoInformada')
  const informada = anuncio?.diferencas.chegada_prevista
  return (
    <>
      {chegada_prevista
        ? t('navios.prevista', { momento: momento(chegada_prevista) })
        : t('geral.naoInformada')}
      <Atraso atraso_da_chegada_h={escala.atraso_da_chegada_h} />
      {informada && <Detalhe>{t('navios.portoInforma', { valor: momento(informada) })}</Detalhe>}
    </>
  )
}
