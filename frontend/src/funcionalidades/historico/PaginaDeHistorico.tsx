import { api, type Escala, ler } from '@/api/cliente'
import { chaveDoPorto, usePorto } from '@/app/porto'
import { CARGAS, momento, POLITICAS, volume } from '@/componentes/formatos'
import { Pagina } from '@/componentes/Pagina'
import { ListaPaginada } from '@/componentes/Paginacao'
import { Tabela } from '@/componentes/Tabela'

export function PaginaDeHistorico() {
  const { porto } = usePorto()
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
        vazio="Nenhuma operação concluída. Elas aparecem aqui quando um berço é liberado."
      >
        {(operacoes) => (
          <Tabela
            legenda="Operações concluídas"
            itens={operacoes}
            chave={(escala: Escala) => escala.id}
            colunas={[
              { nome: 'Navio', valor: (e) => e.navio.nome },
              { nome: 'Berço', valor: (e) => e.atracacao?.berco_identificador },
              {
                nome: 'Carga',
                valor: (e) => `${CARGAS[e.carga.tipo]}, ${volume(e.carga.volume, e.carga.tipo)}`,
              },
              { nome: 'Atracou', valor: (e) => e.atracacao && momento(e.atracacao.inicio) },
              { nome: 'Liberou', valor: (e) => e.atracacao?.fim && momento(e.atracacao.fim) },
              {
                nome: 'Política',
                valor: (e) =>
                  e.atracacao?.politica ? POLITICAS[e.atracacao.politica].nome : 'Escolha manual',
              },
            ]}
          />
        )}
      </ListaPaginada>
    </Pagina>
  )
}
