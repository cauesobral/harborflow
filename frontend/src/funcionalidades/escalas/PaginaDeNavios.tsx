import { type ReactNode, useState } from 'react'
import type { Escala } from '@/api/cliente'
import { usePodeOperar, usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Confirmacao } from '@/componentes/Dialogo'
import { Consulta, Vazio } from '@/componentes/Estados'
import {
  ANUENTES,
  CARGAS,
  comprimento,
  metros,
  momento,
  TIPOS_DE_ATRACACAO,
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
      titulo="Navios"
      descricao="Navios na fila, na mesma ordem do Painel, e os que ainda vão chegar."
      acao={
        podeOperar && <Botao onClick={() => setJanela({ tipo: 'incluir' })}>Incluir navio</Botao>
      }
    >
      <EstadoDaImportacao porto={porto} />
      <Consulta consulta={painel}>
        {({ fila, esperadas }) =>
          fila.length + esperadas.length === 0 ? (
            <Vazio>Nenhum navio na fila nem anunciado.</Vazio>
          ) : (
            <Tabela
              legenda="Navios na fila e esperados"
              itens={[...fila, ...esperadas]}
              chave={(escala: Escala) => escala.id}
              colunas={[
                { nome: 'Navio', valor: navio },
                { nome: 'IMO', valor: (e) => e.navio.imo ?? 'Não informado' },
                { nome: 'Comprimento', valor: (e) => comprimento(e.navio.comprimento_m) },
                { nome: 'Calado', valor: calado },
                { nome: 'Carga', valor: carga },
                { nome: 'Destino', valor: (e) => e.carga.destino || 'Não informado' },
                { nome: 'Chegada', valor: chegada },
                { nome: 'Atracação', valor: (e) => TIPOS_DE_ATRACACAO[e.tipo_de_atracacao] },
                { nome: 'Anuências', valor: anuencias },
              ]}
              acoes={
                podeOperar
                  ? (escala) => (
                      <>
                        <Botao
                          variante="secundario"
                          tamanho="pequeno"
                          aria-label={`Editar ${escala.navio.nome}`}
                          onClick={() => setJanela({ tipo: 'editar', escala })}
                        >
                          Editar
                        </Botao>
                        <Botao
                          variante="secundario"
                          tamanho="pequeno"
                          aria-label={`Cancelar ${escala.navio.nome}`}
                          onClick={() => {
                            cancelar.reset()
                            setJanela({ tipo: 'cancelar', escala })
                          }}
                        >
                          Cancelar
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
          titulo={`Cancelar a escala do ${janela.escala.navio.nome}?`}
          acao="Cancelar escala"
          perigo
          ocupado={cancelar.isPending}
          erro={cancelar.error?.message}
          aoFechar={() => setJanela(null)}
          aoConfirmar={() =>
            cancelar.mutate(janela.escala.id, {
              onSuccess: () => {
                setJanela(null)
                avisar(`Escala do ${janela.escala.navio.nome} cancelada.`)
              },
            })
          }
        >
          O navio sai da lista, e isso não pode ser desfeito. Se ele voltar ao porto, inclua-o de
          novo.
        </Confirmacao>
      )}
    </Pagina>
  )
}

function anuencias({ anuencias }: Escala): string {
  const faltam = Object.keys(ANUENTES).length - anuencias.length
  return faltam > 0 ? `Faltam ${faltam}` : 'Completas'
}

const oQueFalta = (capacidade: number | null | undefined, calado: number | null) =>
  [!capacidade && 'Falta a capacidade', calado === null && 'Falta o calado']
    .filter(Boolean)
    .join('. ') || 'Falta o comprimento'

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
      {informado && <Detalhe>O porto informa {metros(informado)}</Detalhe>}
    </>
  )
}

const descrever = (
  { tipo, volume: total }: Pick<Escala['carga'], 'tipo' | 'volume'>,
  estimado: boolean,
) => `${CARGAS[tipo]}, ${volume(total, tipo, estimado)}`

function carga({ carga, volume_estimado, anuncio }: Escala): ReactNode {
  const informada = anuncio?.diferencas.carga
  return (
    <>
      {descrever(carga, volume_estimado)}
      {anuncio && <Detalhe>{anuncio.mercadorias}</Detalhe>}
      {anuncio?.berco && <Detalhe>Destino no porto: {anuncio.berco}</Detalhe>}
      {informada && (
        <Detalhe>O porto informa {descrever(informada, informada.volume_estimado)}</Detalhe>
      )}
    </>
  )
}

function chegada({ situacao, chegou_em, chegada_prevista, anuncio }: Escala): ReactNode {
  if (chegou_em) return momento(chegou_em)
  if (situacao !== 'ESPERADA') return 'Não informada'
  const informada = anuncio?.diferencas.chegada_prevista
  return (
    <>
      {chegada_prevista ? `Prevista para ${momento(chegada_prevista)}` : 'Não informada'}
      {informada && <Detalhe>O porto informa {momento(informada)}</Detalhe>}
    </>
  )
}

function Detalhe({ children }: { children: ReactNode }) {
  return <span className="block font-normal text-sm text-suave">{children}</span>
}
