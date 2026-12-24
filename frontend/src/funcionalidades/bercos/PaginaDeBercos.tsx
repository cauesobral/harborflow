import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api, type Berco, ler } from '@/api/cliente'
import { chaveDoPorto, useOperacao, usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Confirmacao } from '@/componentes/Dialogo'
import { Consulta, Vazio } from '@/componentes/Estados'
import { CARGAS, comprimento, metros } from '@/componentes/formatos'
import { Pagina } from '@/componentes/Pagina'
import { Tabela } from '@/componentes/Tabela'
import { FormularioDeBerco } from './FormularioDeBerco'

type Janela = { tipo: 'criar' } | { tipo: 'editar' | 'excluir'; berco: Berco }

export function PaginaDeBercos() {
  const { porto } = usePorto()
  const avisar = useAvisar()
  const [janela, setJanela] = useState<Janela | null>(null)
  const bercos = useQuery({
    queryKey: [...chaveDoPorto(porto.id), 'bercos'],
    queryFn: () =>
      ler(
        api.GET('/api/v1/portos/{porto_id}/bercos', { params: { path: { porto_id: porto.id } } }),
      ),
  })
  const excluir = useOperacao(porto.id, (bercoId: string) =>
    ler(
      api.DELETE('/api/v1/portos/{porto_id}/bercos/{berco_id}', {
        params: { path: { porto_id: porto.id, berco_id: bercoId } },
      }),
    ),
  )

  return (
    <Pagina
      titulo="Berços"
      descricao={`Cadastro do ${porto.nome}. Um berço em manutenção não recebe navios.`}
      acao={<Botao onClick={() => setJanela({ tipo: 'criar' })}>Cadastrar berço</Botao>}
    >
      <Consulta consulta={bercos}>
        {(lista) =>
          lista.length === 0 ? (
            <Vazio>Nenhum berço cadastrado. Sem berços, nenhum navio pode atracar.</Vazio>
          ) : (
            <Tabela
              legenda="Berços do porto"
              itens={lista}
              chave={(berco) => berco.id}
              colunas={[
                { nome: 'Berço', valor: (b) => b.identificador },
                { nome: 'Navios até', valor: (b) => comprimento(b.comprimento_max_m) },
                {
                  nome: 'Calado até',
                  valor: (b) => (b.calado_max_m ? metros(b.calado_max_m) : 'O do canal'),
                },
                {
                  nome: 'Cargas',
                  valor: (b) => b.tipos_carga.map((tipo) => CARGAS[tipo]).join(', '),
                },
                { nome: 'Situação', valor: situacao },
              ]}
              acoes={(berco) => (
                <>
                  <Botao
                    variante="secundario"
                    tamanho="pequeno"
                    aria-label={`Editar ${berco.identificador}`}
                    onClick={() => setJanela({ tipo: 'editar', berco })}
                  >
                    Editar
                  </Botao>
                  <Botao
                    variante="secundario"
                    tamanho="pequeno"
                    aria-label={`Excluir ${berco.identificador}`}
                    onClick={() => {
                      excluir.reset()
                      setJanela({ tipo: 'excluir', berco })
                    }}
                  >
                    Excluir
                  </Botao>
                </>
              )}
            />
          )
        }
      </Consulta>

      {(janela?.tipo === 'criar' || janela?.tipo === 'editar') && (
        <FormularioDeBerco
          berco={janela.tipo === 'editar' ? janela.berco : undefined}
          aoFechar={() => setJanela(null)}
        />
      )}
      {janela?.tipo === 'excluir' && (
        <Confirmacao
          titulo={`Excluir o ${janela.berco.identificador}?`}
          acao="Excluir berço"
          perigo
          ocupado={excluir.isPending}
          erro={excluir.error?.message}
          aoFechar={() => setJanela(null)}
          aoConfirmar={() =>
            excluir.mutate(janela.berco.id, {
              onSuccess: () => {
                setJanela(null)
                avisar(`${janela.berco.identificador} excluído.`)
              },
            })
          }
        >
          Isso não pode ser desfeito. Só é possível excluir um berço que nunca recebeu navios; para
          os outros, use a manutenção.
        </Confirmacao>
      )}
    </Pagina>
  )
}

function situacao({ escala, em_manutencao }: Berco): string {
  if (escala) return `Ocupado por ${escala.navio.nome}`
  return em_manutencao ? 'Em manutenção' : 'Livre'
}
