import { t } from 'i18next'
import { type ReactNode, useState } from 'react'
import type { Escala, Painel } from '@/api/cliente'
import { usePodeOperar, usePorto } from '@/app/porto'
import { Botao } from '@/componentes/Botao'
import { Consulta } from '@/componentes/Estados'
import {
  acaoDoEvento,
  momento,
  momentoOuNada,
  nomeDaCarga,
  nomeDoMotivo,
  volume,
} from '@/componentes/formatos'
import { ListaPorSituacao } from '@/componentes/ListaPorSituacao'
import { Pagina } from '@/componentes/Pagina'
import { Tabela } from '@/componentes/Tabela'
import { Atraso } from '@/funcionalidades/escalas/Atraso'
import { useSemInformacao } from '@/funcionalidades/importacao/consultas'
import { EstadoDaImportacao } from '@/funcionalidades/importacao/EstadoDaImportacao'
import { atracou } from './atracou'
import { usePainel } from './consultas'
import { type Janela, JanelaDaEscala } from './JanelaDaEscala'

export function PaginaDeMovimentacao() {
  const { porto } = usePorto()
  const painel = usePainel(porto.id)
  return (
    <Pagina titulo={t('menu.movimentacao')} descricao={t('movimentacao.descricao')}>
      <EstadoDaImportacao porto={porto} />
      <Consulta consulta={painel}>{(dados) => <Listas painel={dados} />}</Consulta>
    </Pagina>
  )
}

function Listas({ painel }: { painel: Painel }) {
  const { esperadas, fila, bercos } = painel
  const [janela, setJanela] = useState<Janela | null>(null)
  const semInformacao = useSemInformacao(painel)
  const atracadas = bercos.flatMap((berco) => berco.escala ?? [])

  const nomeDoNavio = (e: Escala) => e.navio.nome
  const comum = {
    chave: (e: Escala) => e.id,
    nomeDoItem: nomeDoNavio,
    acoes: (escala: Escala) => (
      <Acoes escala={escala} aoEscolher={(acao) => setJanela({ escala, acao })} />
    ),
  }
  const navio = { nome: t('geral.navio'), valor: nomeDoNavio }
  const carga = {
    nome: t('geral.carga'),
    valor: (e: Escala) =>
      `${nomeDaCarga(e.carga.tipo)}${t('geral.virgula')}${volume(e.carga.volume, e.carga.tipo, e.volume_estimado)}`,
    resumo: 'linha' as const,
  }

  // O aviso no alto da página já diz que não há leitura do porto
  if (semInformacao) return null

  return (
    <>
      <ListaPorSituacao
        legenda={t('movimentacao.situacoes')}
        nomeDoNavio={nomeDoNavio}
        situacoes={[
          {
            id: 'atracados',
            nome: t('movimentacao.atracados'),
            itens: atracadas,
            vazio: t('movimentacao.nenhumAtracado'),
            tabela: (itens) => (
              <Tabela
                {...comum}
                legenda={t('movimentacao.naviosAtracados')}
                itens={itens}
                colunas={[
                  navio,
                  {
                    nome: t('geral.berco'),
                    valor: (e) => e.atracacao?.berco_identificador,
                    resumo: 'lado',
                  },
                  carga,
                  { nome: t('geral.atracou'), valor: atracou },
                  {
                    nome: t('movimentacao.operacao'),
                    valor: (e) => <Operacao escala={e} clima={painel.clima} />,
                    resumo: 'lado',
                  },
                ]}
              />
            ),
          },
          {
            id: 'fundeados',
            nome: t('movimentacao.fundeados'),
            itens: fila,
            vazio: t('movimentacao.nenhumFundeado'),
            tabela: (itens) => (
              <Tabela
                {...comum}
                legenda={t('movimentacao.naviosFundeados')}
                itens={itens}
                colunas={[
                  navio,
                  carga,
                  { nome: t('geral.chegou'), valor: chegada, resumo: 'lado' },
                ]}
              />
            ),
          },
          {
            id: 'esperados',
            nome: t('movimentacao.esperados'),
            itens: esperadas,
            vazio: t('movimentacao.nenhumEsperado'),
            tabela: (itens) => (
              <Tabela
                {...comum}
                legenda={t('movimentacao.naviosEsperados')}
                itens={itens}
                colunas={[
                  navio,
                  carga,
                  {
                    nome: t('movimentacao.previsao'),
                    valor: (e) =>
                      e.chegada_prevista && (
                        <>
                          {momento(e.chegada_prevista)}
                          <Atraso atraso_da_chegada_h={e.atraso_da_chegada_h} />
                        </>
                      ),
                    resumo: 'lado',
                  },
                ]}
              />
            ),
          },
        ]}
      />
      {janela && (
        <JanelaDaEscala janela={janela} painel={painel} aoFechar={() => setJanela(null)} />
      )}
    </>
  )
}

function Acoes({
  escala,
  aoEscolher,
}: {
  escala: Escala
  aoEscolher: (acao: Janela['acao']) => void
}) {
  const podeOperar = usePodeOperar()
  const { nome } = escala.navio
  return (
    <>
      {podeOperar &&
        escala.proximos_eventos.map((evento) => (
          <Botao
            key={evento}
            variante="secundario"
            tamanho="pequeno"
            aria-label={`${acaoDoEvento(evento)}: ${nome}`}
            onClick={() => aoEscolher(evento)}
          >
            {acaoDoEvento(evento)}
          </Botao>
        ))}
      <Botao
        variante="secundario"
        tamanho="pequeno"
        aria-label={t('geral.diarioDe', { nome })}
        onClick={() => aoEscolher('DIARIO')}
      >
        {t('geral.diario')}
      </Botao>
    </>
  )
}

function chegada({ chegou_em, na_fila_desde }: Escala): ReactNode {
  return (
    <>
      {momentoOuNada(chegou_em ?? null)}
      {na_fila_desde && (
        <span className="block text-sm text-suave">
          {t('movimentacao.perdeuAVez', { momento: momento(na_fila_desde) })}
        </span>
      )}
    </>
  )
}

function Operacao({ escala, clima }: { escala: Escala; clima: Painel['clima'] }) {
  const { atracacao, produtividade, carga } = escala
  if (atracacao?.operacao_fim)
    return t('movimentacao.encerrada', { momento: momento(atracacao.operacao_fim) })
  if (!atracacao?.operacao_inicio) {
    // O porto diz quem está atracado, mas não se já começou a operar
    return atracacao?.operador_id ? t('movimentacao.naoIniciada') : t('geral.naoInformada')
  }
  const parada = atracacao.paradas.find((p) => !p.fim)
  const alertas = [
    !parada && clima?.cargas_paradas.includes(carga.tipo) && t('movimentacao.chove'),
    produtividade?.abaixo_da_minima && t('movimentacao.abaixoDaMinima'),
  ].filter(Boolean)
  return (
    <>
      {parada
        ? t('movimentacao.paradaDesde', {
            momento: momento(parada.inicio),
            motivo: nomeDoMotivo(parada.motivo).toLowerCase(),
          })
        : t('movimentacao.desde', { momento: momento(atracacao.operacao_inicio) })}
      {produtividade?.prazo && !produtividade.abaixo_da_minima && (
        <span className="block text-sm text-suave">
          {t('movimentacao.terminarAte', { momento: momento(produtividade.prazo) })}
        </span>
      )}
      {alertas.map((alerta) => (
        <strong key={String(alerta)} className="block font-semibold text-erro text-sm">
          {alerta}
        </strong>
      ))}
    </>
  )
}
