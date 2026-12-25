import { t } from 'i18next'
import { useState } from 'react'
import type { EscalaNaFila, Painel } from '@/api/cliente'
import { usePorto } from '@/app/porto'
import { Consulta } from '@/componentes/Estados'
import { useTitulo } from '@/componentes/useTitulo'
import { useSemInformacao } from '@/funcionalidades/importacao/consultas'
import { EstadoDaImportacao } from '@/funcionalidades/importacao/EstadoDaImportacao'
import { usePainel } from '@/funcionalidades/movimentacao/consultas'
import { type Janela, JanelaDaEscala } from '@/funcionalidades/movimentacao/JanelaDaEscala'
import { Cais } from './Cais'
import { Condicoes } from './Condicoes'
import { Fila } from './Fila'
import { Sugestao } from './Sugestao'

export function PaginaDoPainel() {
  const { porto } = usePorto()
  useTitulo(t('menu.painel'))
  const painel = usePainel(porto.id)
  return <Consulta consulta={painel}>{(dados) => <Operacao painel={dados} />}</Consulta>
}

function Operacao({ painel }: { painel: Painel }) {
  const { fila, bercos, sugestao } = painel
  const [janela, setJanela] = useState<Janela | null>(null)
  const sugerido = fila.find((escala) => escala.id === sugestao?.escala_id)
  const semInformacao = useSemInformacao(painel)
  const atracar = (escala: EscalaNaFila) => setJanela({ escala, acao: 'ATRACACAO' })

  if (semInformacao) {
    return (
      <>
        <div className="mx-auto max-w-7xl px-5 pt-8">
          <EstadoDaImportacao porto={painel.porto} />
        </div>
        <Condicoes painel={painel} />
      </>
    )
  }
  return (
    <>
      <Sugestao painel={painel} sugerido={sugerido} aoAtracar={atracar} />
      {bercos.length > 0 && (
        <Cais
          painel={painel}
          sugerido={sugerido}
          aoRegistrar={(escala, acao) => setJanela({ escala, acao })}
        />
      )}
      <div className="mx-auto max-w-7xl px-5 pt-4">
        <EstadoDaImportacao porto={painel.porto} />
      </div>
      <Condicoes painel={painel} />
      <Fila painel={painel} aoAtracar={atracar} />
      {janela && (
        <JanelaDaEscala janela={janela} painel={painel} aoFechar={() => setJanela(null)} />
      )}
    </>
  )
}
