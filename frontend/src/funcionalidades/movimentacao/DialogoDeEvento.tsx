import { useState } from 'react'
import type { Escala, MotivoDaParada, Painel } from '@/api/cliente'
import { useAvisar } from '@/componentes/Avisos'
import { Campo, Selecao } from '@/componentes/Campo'
import { DialogoDeFormulario } from '@/componentes/Dialogo'
import { doCampo, EVENTOS, MOTIVOS_DE_PARADA, paraCampo } from '@/componentes/formatos'
import { type EventoRegistravel, useRegistrar } from './consultas'

type Props = {
  escala: Escala
  evento: EventoRegistravel
  painel: Painel
  aoFechar: () => void
}

export function DialogoDeEvento({ escala, evento, painel, aoFechar }: Props) {
  const avisar = useAvisar()
  const registrar = useRegistrar(painel.porto.id)
  const [quando, setQuando] = useState(() => paraCampo(new Date()))
  const [motivo, setMotivo] = useState('')
  const chove = painel.clima?.cargas_paradas.includes(escala.carga.tipo)
  const [parada, setParada] = useState<MotivoDaParada>(chove ? 'CHUVA' : 'EQUIPAMENTO')
  const { nome, acao } = EVENTOS[evento]
  const perdeuAVez = evento === 'PERDA_DA_VEZ'
  return (
    <DialogoDeFormulario
      titulo={`${nome}: ${escala.navio.nome}`}
      acao={acao}
      ocupado={registrar.isPending}
      desabilitado={!quando || (perdeuAVez && !motivo.trim())}
      erro={registrar.error?.message}
      aoFechar={aoFechar}
      aoEnviar={() =>
        registrar.mutate(
          {
            id: escala.id,
            evento,
            ocorrido_em: doCampo(quando),
            motivo: perdeuAVez ? motivo : undefined,
            motivo_da_parada: evento === 'PARADA' ? parada : undefined,
          },
          {
            onSuccess: () => {
              aoFechar()
              avisar(`${escala.navio.nome}: ${nome.toLowerCase()} no registro.`)
            },
          },
        )
      }
    >
      {evento === 'PARADA' && (
        <Selecao
          rotulo="Motivo da parada"
          dica="Chuva, vento e infraestrutura do porto não contam contra a produtividade."
          value={parada}
          onChange={(e) => setParada(e.target.value as MotivoDaParada)}
        >
          {Object.entries(MOTIVOS_DE_PARADA).map(([valor, texto]) => (
            <option key={valor} value={valor}>
              {texto}
            </option>
          ))}
        </Selecao>
      )}
      {perdeuAVez && (
        <Campo
          rotulo="Motivo"
          dica="Por exemplo, recusou o berço ou mudou o pedido. O navio vai para o fim da fila."
          maxLength={100}
          value={motivo}
          onChange={(e) => setMotivo(e.target.value)}
        />
      )}
      <Campo
        rotulo="Data e hora"
        dica="Quando aconteceu, e não quando você está registrando."
        type="datetime-local"
        value={quando}
        onChange={(e) => setQuando(e.target.value)}
      />
    </DialogoDeFormulario>
  )
}
