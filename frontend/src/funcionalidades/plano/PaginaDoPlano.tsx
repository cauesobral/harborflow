import { Link } from 'react-router'
import type { Plano } from '@/api/cliente'
import { usePorto } from '@/app/porto'
import { estiloDeBotao } from '@/componentes/Botao'
import { Consulta, Vazio } from '@/componentes/Estados'
import { momento, momentoOuNada } from '@/componentes/formatos'
import { Pagina } from '@/componentes/Pagina'
import { Tabela } from '@/componentes/Tabela'
import { usePlano } from './consultas'
import { LinhaDoTempo } from './LinhaDoTempo'

export function PaginaDoPlano() {
  const { porto } = usePorto()
  const plano = usePlano(porto.id)
  return (
    <Pagina
      titulo="Plano de berços"
      descricao="Previsão de quem ocupa cada berço, pela ordem da fila e pelo tempo estimado de operação. Não conta com vento, chuva, maré nem anuências pendentes."
      acao={
        <Link to="simulacao" className={estiloDeBotao()}>
          Simular atraso
        </Link>
      }
    >
      <Consulta consulta={plano}>{(dados) => <Previsao plano={dados} />}</Consulta>
    </Pagina>
  )
}

function Previsao({ plano }: { plano: Plano }) {
  const atracacoes = plano.bercos
    .flatMap(({ identificador, ocupacoes }) =>
      ocupacoes.map((ocupacao) => ({ ...ocupacao, berco: identificador })),
    )
    .sort((a, b) => (a.inicio ?? '').localeCompare(b.inicio ?? ''))
  if (atracacoes.length === 0) {
    return <Vazio>Nenhum navio atracado, na fila ou esperado cabe nos berços em uso.</Vazio>
  }
  return (
    <div className="grid grid-cols-1 gap-10">
      <LinhaDoTempo plano={plano} />
      {plano.sem_berco.length > 0 && (
        <section aria-labelledby="sem-berco">
          <h2 id="sem-berco">Sem berço previsto ({plano.sem_berco.length})</h2>
          <p className="mt-1.5 text-suave">{plano.sem_berco.join(', ')}.</p>
        </section>
      )}
      <section aria-labelledby="ordem-prevista">
        <h2 id="ordem-prevista" className="mb-2">
          Ordem prevista
        </h2>
        <Tabela
          legenda="Atracações previstas"
          itens={atracacoes}
          chave={(o) => o.escala_id}
          colunas={[
            { nome: 'Navio', valor: (o) => o.navio },
            { nome: 'Berço', valor: (o) => o.berco },
            { nome: 'Entrada', valor: (o) => momentoOuNada(o.inicio) },
            { nome: 'Saída prevista', valor: (o) => momento(o.fim) },
            { nome: 'Situação', valor: (o) => (o.atracado ? 'Atracado' : 'Previsto') },
          ]}
        />
      </section>
    </div>
  )
}
