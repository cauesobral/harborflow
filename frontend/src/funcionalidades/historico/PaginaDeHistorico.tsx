import { useState } from 'react'
import { api, type Escala, ler } from '@/api/cliente'
import { chaveDoPorto, usePorto } from '@/app/porto'
import { Botao } from '@/componentes/Botao'
import { CARGAS, duracao, momento, POLITICAS, volume } from '@/componentes/formatos'
import { Pagina } from '@/componentes/Pagina'
import { ListaPaginada } from '@/componentes/Paginacao'
import { Tabela } from '@/componentes/Tabela'
import { Diario } from '@/funcionalidades/movimentacao/Diario'

export function PaginaDeHistorico() {
  const { porto } = usePorto()
  const [aberta, setAberta] = useState<Escala | null>(null)
  return (
    <Pagina titulo="Histórico" descricao="Operações concluídas, das mais recentes às mais antigas.">
      <ListaPaginada
        chave={[...chaveDoPorto(porto.id), 'historico']}
        buscar={(query) =>
          ler(
            api.GET('/api/v1/portos/{porto_id}/historico', {
              params: { path: { porto_id: porto.id }, query },
            }),
          )
        }
        vazio="Nenhuma operação concluída. Elas aparecem aqui depois da saída do navio."
      >
        {(operacoes) => (
          <Tabela
            legenda="Operações concluídas"
            itens={operacoes}
            chave={(escala: Escala) => escala.id}
            colunas={[
              { nome: 'Navio', valor: (e) => e.navio.nome },
              { nome: 'Berço', valor: bercos },
              {
                nome: 'Carga',
                valor: (e) => `${CARGAS[e.carga.tipo]}, ${volume(e.carga.volume, e.carga.tipo)}`,
              },
              { nome: 'Chegou', valor: (e) => e.chegou_em && momento(e.chegou_em) },
              { nome: 'Atracou', valor: (e) => e.atracacao && momento(e.atracacao.inicio) },
              { nome: 'Saiu', valor: (e) => e.atracacao?.fim && momento(e.atracacao.fim) },
              { nome: 'Espera', valor: (e) => duracao(e.tempos.espera_para_atracar_h) },
              { nome: 'Atracado', valor: (e) => duracao(e.tempos.atracado_h) },
              {
                nome: 'Política',
                valor: (e) =>
                  e.atracacao?.politica ? POLITICAS[e.atracacao.politica].nome : 'Escolha manual',
              },
            ]}
            acoes={(e) => (
              <Botao
                variante="secundario"
                tamanho="pequeno"
                aria-label={`Diário: ${e.navio.nome}`}
                onClick={() => setAberta(e)}
              >
                Diário
              </Botao>
            )}
          />
        )}
      </ListaPaginada>
      {aberta && <Diario escala={aberta} portoId={porto.id} aoFechar={() => setAberta(null)} />}
    </Pagina>
  )
}

/** Os berços por onde o navio passou, em ordem. */
function bercos({ atracacoes_anteriores, atracacao }: Escala): string {
  return [...atracacoes_anteriores, ...(atracacao ? [atracacao] : [])]
    .map((passagem) => passagem.berco_identificador)
    .join(', depois ')
}
