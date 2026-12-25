import { t } from 'i18next'
import { type ReactNode, useState } from 'react'
import type { Escala } from '@/api/cliente'
import { usePodeOperar, usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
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
import { Pagina } from '@/componentes/Pagina'
import { Tabela } from '@/componentes/Tabela'
import { EstadoDaImportacao } from '@/funcionalidades/importacao/EstadoDaImportacao'
import { usePainel } from '@/funcionalidades/movimentacao/consultas'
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
            <Tabela
              legenda={t('navios.legenda')}
              itens={[...fila, ...esperadas]}
              chave={(escala: Escala) => escala.id}
              colunas={[
                { nome: t('geral.navio'), valor: navio },
                { nome: 'IMO', valor: (e) => e.navio.imo ?? t('geral.naoInformado') },
                { nome: t('navios.comprimento'), valor: (e) => comprimento(e.navio.comprimento_m) },
                { nome: t('navios.calado'), valor: calado },
                { nome: t('geral.carga'), valor: carga },
                {
                  nome: t('navio.destino'),
                  valor: (e) => e.carga.destino || t('geral.naoInformado'),
                },
                { nome: t('eventos.CHEGADA.nome'), valor: chegada },
                {
                  nome: t('eventos.ATRACACAO.nome'),
                  valor: (e) => nomeDoTipoDeAtracacao(e.tipo_de_atracacao),
                },
                { nome: t('navios.anuencias'), valor: anuencias },
              ]}
              acoes={
                podeOperar
                  ? (escala) => (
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
              }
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

function anuencias({ anuencias }: Escala): string {
  const faltam = ANUENTES.length - anuencias.length
  return faltam > 0 ? t('navios.faltam', { total: faltam }) : t('navios.completas')
}

const oQueFalta = (capacidade: number | null | undefined, calado: number | null) =>
  [!capacidade && t('navios.faltaCapacidade'), calado === null && t('navios.faltaCalado')]
    .filter(Boolean)
    .join(`${t('navios.separador')} `) || t('navios.faltaComprimento')

function navio({ navio, calado_m, a_completar }: Escala): ReactNode {
  return (
    <>
      {navio.nome}
      {a_completar && <Detalhe>{oQueFalta(navio.capacidade, calado_m)}</Detalhe>}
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
) => `${nomeDaCarga(tipo)}, ${volume(total, tipo, estimado)}`

function carga({ carga, volume_estimado, anuncio }: Escala): ReactNode {
  const informada = anuncio?.diferencas.carga
  return (
    <>
      {descrever(carga, volume_estimado)}
      {anuncio && <Detalhe>{anuncio.mercadorias}</Detalhe>}
      {anuncio?.berco && <Detalhe>{t('navios.destinoNoPorto', { berco: anuncio.berco })}</Detalhe>}
      {informada && (
        <Detalhe>
          {t('navios.portoInforma', { valor: descrever(informada, informada.volume_estimado) })}
        </Detalhe>
      )}
    </>
  )
}

function chegada({ situacao, chegou_em, chegada_prevista, anuncio }: Escala): ReactNode {
  if (chegou_em) return momento(chegou_em)
  if (situacao !== 'ESPERADA') return t('geral.naoInformada')
  const informada = anuncio?.diferencas.chegada_prevista
  return (
    <>
      {chegada_prevista
        ? t('navios.prevista', { momento: momento(chegada_prevista) })
        : t('geral.naoInformada')}
      {informada && <Detalhe>{t('navios.portoInforma', { valor: momento(informada) })}</Detalhe>}
    </>
  )
}

function Detalhe({ children }: { children: ReactNode }) {
  return <span className="block font-normal text-sm text-suave">{children}</span>
}
