import { Link } from 'react-router'
import { usePorto } from '@/app/porto'
import { estiloDeBotao } from '@/componentes/Botao'
import { Consulta, Vazio } from '@/componentes/Estados'
import { Pagina } from '@/componentes/Pagina'
import { usePlano } from '@/funcionalidades/plano/consultas'
import { type Pedido, usePedido, useSimulacao } from './consultas'
import { FormularioDeAtraso } from './FormularioDeAtraso'
import { Resultado } from './Resultado'

export function PaginaDeSimulacao() {
  const { porto } = usePorto()
  const plano = usePlano(porto.id)
  const { pedido, simular, limpar } = usePedido()
  return (
    <Pagina
      titulo="Simular atraso"
      descricao="Veja o que um atraso causa nos outros navios e se vale ajustar o plano de berços. Os horários são estimados pelo tipo e pela quantidade da carga. Simular não altera nada no porto."
      acao={
        <Link to=".." relative="path" className={estiloDeBotao('secundario')}>
          Voltar ao plano
        </Link>
      }
    >
      <Consulta consulta={plano}>
        {({ bercos }) => {
          const navios = bercos
            .flatMap(({ identificador, ocupacoes }) =>
              ocupacoes.map(({ escala_id, navio, atracado }) => ({
                id: escala_id,
                nome: navio,
                berco: identificador,
                atracado,
              })),
            )
            .sort((a, b) => a.nome.localeCompare(b.nome))
          if (navios.length === 0) return <Vazio>Não há navios no plano para simular.</Vazio>
          return (
            <div className="grid grid-cols-1 gap-10">
              <FormularioDeAtraso navios={navios} pedido={pedido} aoSimular={simular} />
              {pedido && <Simulado pedido={pedido} aoAplicar={limpar} />}
            </div>
          )
        }}
      </Consulta>
    </Pagina>
  )
}

function Simulado({ pedido, aoAplicar }: { pedido: Pedido; aoAplicar: () => void }) {
  const { porto } = usePorto()
  const simulacao = useSimulacao(porto.id, pedido)
  return (
    <Consulta consulta={simulacao}>
      {(dados) => (
        <Resultado
          key={JSON.stringify(pedido)}
          simulacao={dados}
          pedido={pedido}
          aoAplicar={aoAplicar}
        />
      )}
    </Consulta>
  )
}
