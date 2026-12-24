import { useState } from 'react'
import type { Escala, EscalaNaFila, Painel } from '@/api/cliente'
import { usePorto } from '@/app/porto'
import { Consulta } from '@/componentes/Estados'
import { useTitulo } from '@/componentes/useTitulo'
import { type EventoRegistravel, usePainel } from '@/funcionalidades/movimentacao/consultas'
import { DialogoDeAtracacao } from '@/funcionalidades/movimentacao/DialogoDeAtracacao'
import { DialogoDeEvento } from '@/funcionalidades/movimentacao/DialogoDeEvento'
import { Cais } from './Cais'
import { Condicoes } from './Condicoes'
import { Fila } from './Fila'
import { Sugestao } from './Sugestao'

type Janela =
  | { tipo: 'atracar'; escala: EscalaNaFila }
  | { tipo: 'registrar'; escala: Escala; evento: EventoRegistravel }

export function PaginaDoPainel() {
  const { porto } = usePorto()
  useTitulo('Painel')
  const painel = usePainel(porto.id)
  return <Consulta consulta={painel}>{(dados) => <Operacao painel={dados} />}</Consulta>
}

function Operacao({ painel }: { painel: Painel }) {
  const { porto, fila, bercos, sugestao } = painel
  const [janela, setJanela] = useState<Janela | null>(null)
  const sugerido = fila.find((escala) => escala.id === sugestao?.escala_id)
  const atracar = (escala: EscalaNaFila) => setJanela({ tipo: 'atracar', escala })

  return (
    <>
      <Sugestao painel={painel} sugerido={sugerido} aoAtracar={atracar} />
      {bercos.length > 0 && (
        <Cais
          painel={painel}
          sugerido={sugerido}
          aoRegistrar={(escala, evento) => setJanela({ tipo: 'registrar', escala, evento })}
        />
      )}
      <Condicoes painel={painel} />
      <Fila painel={painel} aoAtracar={atracar} />

      {janela?.tipo === 'atracar' && (
        <DialogoDeAtracacao
          escala={fila.find((escala) => escala.id === janela.escala.id) ?? janela.escala}
          bercos={bercos}
          sugestao={sugestao}
          portoId={porto.id}
          aoFechar={() => setJanela(null)}
        />
      )}
      {janela?.tipo === 'registrar' && (
        <DialogoDeEvento {...janela} portoId={porto.id} aoFechar={() => setJanela(null)} />
      )}
    </>
  )
}
