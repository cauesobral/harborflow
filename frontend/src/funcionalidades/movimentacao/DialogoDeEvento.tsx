import { t } from 'i18next'
import { useState } from 'react'
import type { Escala, MotivoDaParada, Painel } from '@/api/cliente'
import { useAvisar } from '@/componentes/Avisos'
import { Campo, Selecao } from '@/componentes/Campo'
import { DialogoDeFormulario } from '@/componentes/Dialogo'
import {
  acaoDoEvento,
  doCampo,
  MOTIVOS_DE_PARADA,
  nomeDoEvento,
  nomeDoMotivo,
  paraCampo,
} from '@/componentes/formatos'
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
  const nome = nomeDoEvento(evento)
  const perdeuAVez = evento === 'PERDA_DA_VEZ'
  return (
    <DialogoDeFormulario
      titulo={`${nome}: ${escala.navio.nome}`}
      acao={acaoDoEvento(evento)}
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
              avisar(
                t('evento.registrado', { navio: escala.navio.nome, evento: nome.toLowerCase() }),
              )
            },
          },
        )
      }
    >
      {evento === 'PARADA' && (
        <Selecao
          rotulo={t('evento.motivoDaParada')}
          dica={t('evento.dicaDaParada')}
          value={parada}
          onChange={(e) => setParada(e.target.value as MotivoDaParada)}
        >
          {MOTIVOS_DE_PARADA.map((valor) => (
            <option key={valor} value={valor}>
              {nomeDoMotivo(valor)}
            </option>
          ))}
        </Selecao>
      )}
      {perdeuAVez && (
        <Campo
          rotulo={t('geral.motivo')}
          dica={t('evento.dicaDaPerda')}
          maxLength={100}
          value={motivo}
          onChange={(e) => setMotivo(e.target.value)}
        />
      )}
      <Campo
        rotulo={t('geral.dataEHora')}
        dica={t('evento.dicaDoHorario')}
        type="datetime-local"
        value={quando}
        onChange={(e) => setQuando(e.target.value)}
      />
    </DialogoDeFormulario>
  )
}
