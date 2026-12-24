import { useState } from 'react'
import type { Escala } from '@/api/cliente'
import { useAvisar } from '@/componentes/Avisos'
import { Campo } from '@/componentes/Campo'
import { DialogoDeFormulario } from '@/componentes/Dialogo'
import { doCampo, EVENTOS, paraCampo } from '@/componentes/formatos'
import { type EventoRegistravel, useRegistrar } from './consultas'

type Props = { escala: Escala; evento: EventoRegistravel; portoId: string; aoFechar: () => void }

export function DialogoDeEvento({ escala, evento, portoId, aoFechar }: Props) {
  const avisar = useAvisar()
  const registrar = useRegistrar(portoId)
  const [quando, setQuando] = useState(() => paraCampo(new Date()))
  const { nome, acao } = EVENTOS[evento]
  return (
    <DialogoDeFormulario
      titulo={`${nome}: ${escala.navio.nome}`}
      acao={acao}
      ocupado={registrar.isPending}
      desabilitado={!quando}
      erro={registrar.error?.message}
      aoFechar={aoFechar}
      aoEnviar={() =>
        registrar.mutate(
          { id: escala.id, evento, ocorrido_em: doCampo(quando) },
          {
            onSuccess: () => {
              aoFechar()
              avisar(`${escala.navio.nome}: ${nome.toLowerCase()} no registro.`)
            },
          },
        )
      }
    >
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
