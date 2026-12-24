import { useState } from 'react'
import type { Berco, EscalaNaFila, Painel } from '@/api/cliente'
import { usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Confirmacao } from '@/componentes/Dialogo'
import { Consulta } from '@/componentes/Estados'
import { useTitulo } from '@/componentes/useTitulo'
import { Cais } from './Cais'
import { Condicoes } from './Condicoes'
import { type Atracacao, useAtracar, useAvancarTurno, useLiberar, usePainel } from './consultas'
import { DialogoDeAtracacao } from './DialogoDeAtracacao'
import { Fila } from './Fila'
import { Sugestao } from './Sugestao'

type Janela =
  { tipo: 'atracar'; escala: EscalaNaFila } | { tipo: 'liberar'; berco: Berco } | { tipo: 'turno' }

export function PaginaDoPainel() {
  const { porto } = usePorto()
  useTitulo('Painel')
  const painel = usePainel(porto.id)
  return <Consulta consulta={painel}>{(dados) => <Operacao painel={dados} />}</Consulta>
}

function Operacao({ painel }: { painel: Painel }) {
  const { porto, fila, bercos, sugestao } = painel
  const avisar = useAvisar()
  const atracar = useAtracar(porto.id)
  const liberar = useLiberar(porto.id)
  const avancarTurno = useAvancarTurno(porto.id)
  const [janela, setJanela] = useState<Janela | null>(null)
  const sugerido = fila.find((escala) => escala.id === sugestao?.escala_id)

  function abrir(nova: Janela | null) {
    for (const operacao of [atracar, liberar, avancarTurno]) operacao.reset()
    setJanela(nova)
  }

  function confirmarAtracacao(entrada: Atracacao, aoFalhar?: (erro: Error) => void) {
    atracar.mutate(entrada, {
      onSuccess: ({ navio, atracacao }) => {
        setJanela(null)
        avisar(`${navio.nome} atracou no ${atracacao?.berco_identificador}.`)
      },
      onError: aoFalhar,
    })
  }

  return (
    <>
      <Sugestao
        painel={painel}
        sugerido={sugerido}
        ocupado={atracar.isPending}
        aoAtracar={() => {
          if (!sugestao) return
          const { escala_id, berco_id, politica } = sugestao
          confirmarAtracacao({ escala_id, berco_id, politica }, (erro) => avisar(erro.message))
        }}
        aoAvancarTurno={() => abrir({ tipo: 'turno' })}
      />
      {bercos.length > 0 && (
        <Cais
          painel={painel}
          sugerido={sugerido}
          aoLiberar={(berco) => abrir({ tipo: 'liberar', berco })}
        />
      )}
      <Condicoes painel={painel} />
      <Fila painel={painel} aoAtracar={(escala) => abrir({ tipo: 'atracar', escala })} />

      {janela?.tipo === 'atracar' && (
        <DialogoDeAtracacao
          escala={fila.find((escala) => escala.id === janela.escala.id) ?? janela.escala}
          bercos={bercos}
          ocupado={atracar.isPending}
          erro={atracar.error?.message}
          aoAtracar={(berco_id) => confirmarAtracacao({ escala_id: janela.escala.id, berco_id })}
          aoFechar={() => abrir(null)}
        />
      )}
      {janela?.tipo === 'liberar' && janela.berco.escala && (
        <Confirmacao
          titulo={`Liberar o ${janela.berco.identificador}?`}
          acao="Liberar"
          ocupado={liberar.isPending}
          erro={liberar.error?.message}
          aoFechar={() => abrir(null)}
          aoConfirmar={() => {
            const { identificador, escala } = janela.berco
            if (!escala) return
            liberar.mutate(escala.id, {
              onSuccess: () => {
                setJanela(null)
                avisar(`${identificador} liberado.`)
              },
            })
          }}
        >
          A operação do {janela.berco.escala.navio.nome} vai para o histórico, e isso não pode ser
          desfeito.
        </Confirmacao>
      )}
      {janela?.tipo === 'turno' && (
        <Confirmacao
          titulo="Avançar o turno?"
          acao="Avançar turno"
          ocupado={avancarTurno.isPending}
          erro={avancarTurno.error?.message}
          aoFechar={() => abrir(null)}
          aoConfirmar={() =>
            avancarTurno.mutate(undefined, {
              onSuccess: ({ bercos_liberados: n }) => {
                setJanela(null)
                avisar(n === 1 ? '1 berço liberado.' : `${n} berços liberados.`)
              },
            })
          }
        >
          Todos os berços ocupados do {porto.nome} serão liberados, e isso não pode ser desfeito.
        </Confirmacao>
      )}
    </>
  )
}
