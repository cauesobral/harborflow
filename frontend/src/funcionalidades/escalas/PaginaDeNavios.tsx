import { useState } from 'react'
import type { Escala } from '@/api/cliente'
import { usePodeOperar, usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Confirmacao } from '@/componentes/Dialogo'
import { Consulta, Vazio } from '@/componentes/Estados'
import { CARGAS, comprimento, metros, momento, volume } from '@/componentes/formatos'
import { Pagina } from '@/componentes/Pagina'
import { Tabela } from '@/componentes/Tabela'
import { useCancelarEscala, useFila } from './consultas'
import { FormularioDeNavio } from './FormularioDeNavio'

type Janela = { tipo: 'incluir' } | { tipo: 'editar' | 'cancelar'; escala: Escala }

export function PaginaDeNavios() {
  const { porto } = usePorto()
  const podeOperar = usePodeOperar()
  const avisar = useAvisar()
  const fila = useFila(porto.id, 'ORDEM_DE_CHEGADA')
  const cancelar = useCancelarEscala(porto.id)
  const [janela, setJanela] = useState<Janela | null>(null)

  return (
    <Pagina
      titulo="Navios"
      descricao="Navios que esperam atracação, por ordem de chegada."
      acao={
        podeOperar && <Botao onClick={() => setJanela({ tipo: 'incluir' })}>Incluir navio</Botao>
      }
    >
      <Consulta consulta={fila}>
        {(navios) =>
          navios.length === 0 ? (
            <Vazio>Nenhum navio na fila.</Vazio>
          ) : (
            <Tabela
              legenda="Navios na fila"
              itens={navios}
              chave={(escala) => escala.id}
              colunas={[
                { nome: 'Navio', valor: (e) => e.navio.nome },
                { nome: 'Comprimento', valor: (e) => comprimento(e.navio.comprimento_m) },
                { nome: 'Calado', valor: (e) => metros(e.calado_m) },
                {
                  nome: 'Carga',
                  valor: (e) => `${CARGAS[e.carga.tipo]}, ${volume(e.carga.volume, e.carga.tipo)}`,
                },
                { nome: 'Origem', valor: (e) => e.carga.origem || 'Não informada' },
                { nome: 'Destino', valor: (e) => e.carga.destino || 'Não informado' },
                { nome: 'Chegada', valor: (e) => momento(e.chegou_em) },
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
                avisar(`${janela.escala.navio.nome} saiu da fila.`)
              },
            })
          }
        >
          O navio sai da fila, e isso não pode ser desfeito. Se ele voltar ao porto, inclua-o de
          novo.
        </Confirmacao>
      )}
    </Pagina>
  )
}
