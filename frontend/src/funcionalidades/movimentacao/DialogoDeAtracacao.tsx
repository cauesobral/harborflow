import { useState } from 'react'
import type { Berco, EscalaNaFila, Painel } from '@/api/cliente'
import { useAvisar } from '@/componentes/Avisos'
import { Campo, Selecao } from '@/componentes/Campo'
import { DialogoDeFormulario } from '@/componentes/Dialogo'
import { comprimento, doCampo, paraCampo } from '@/componentes/formatos'
import { useAtracar } from './consultas'

type Props = {
  escala: EscalaNaFila
  bercos: Berco[]
  sugestao: Painel['sugestao']
  portoId: string
  aoFechar: () => void
}

/** Registro da atracação. A API já informa quais berços livres aceitam o navio. */
export function DialogoDeAtracacao({ escala, bercos, sugestao, portoId, aoFechar }: Props) {
  const avisar = useAvisar()
  const atracar = useAtracar(portoId)
  const sugerida = sugestao?.escala_id === escala.id ? sugestao : undefined
  const opcoes = bercos.filter((berco) => escala.bercos_livres.includes(berco.id))
  const [escolhido, setEscolhido] = useState(sugerida?.berco_id ?? opcoes[0]?.id ?? '')
  const [quando, setQuando] = useState(() => paraCampo(new Date()))
  const [motivo, setMotivo] = useState('')
  // A fila pode ser recarregada com a janela aberta e tirar o berço da lista
  const bercoId = opcoes.some((b) => b.id === escolhido) ? escolhido : (opcoes[0]?.id ?? '')

  const foraDaOrdem = escala.exige_motivo_em.includes(bercoId)

  return (
    <DialogoDeFormulario
      titulo={`Atracar ${escala.navio.nome}`}
      acao="Atracar"
      ocupado={atracar.isPending}
      desabilitado={!bercoId || !quando || (foraDaOrdem && !motivo.trim())}
      erro={atracar.error?.message}
      aoFechar={aoFechar}
      aoEnviar={() =>
        atracar.mutate(
          {
            escala_id: escala.id,
            berco_id: bercoId,
            politica: sugerida?.berco_id === bercoId ? sugerida.politica : undefined,
            ocorrido_em: doCampo(quando),
            motivo: foraDaOrdem ? motivo : undefined,
          },
          {
            onSuccess: ({ navio, atracacao }) => {
              aoFechar()
              avisar(`${navio.nome} atracou no ${atracacao?.berco_identificador}.`)
            },
          },
        )
      }
    >
      <Selecao
        rotulo="Berço"
        value={bercoId}
        onChange={(evento) => setEscolhido(evento.target.value)}
        dica={
          opcoes.length > 0
            ? `Só aparecem os berços livres que aceitam a carga, o calado e os ${comprimento(escala.navio.comprimento_m)} do navio.`
            : 'Nenhum berço livre aceita este navio agora.'
        }
      >
        {opcoes.map((berco) => (
          <option key={berco.id} value={berco.id}>
            {berco.identificador}, até {comprimento(berco.comprimento_max_m)}
          </option>
        ))}
      </Selecao>
      <Campo
        rotulo="Data e hora da atracação"
        type="datetime-local"
        value={quando}
        onChange={(evento) => setQuando(evento.target.value)}
      />
      {foraDaOrdem && (
        <Campo
          rotulo="Motivo para atracar fora da ordem"
          dica="Há navio à frente na fila que pode usar este berço agora. O motivo fica no diário."
          maxLength={100}
          value={motivo}
          onChange={(evento) => setMotivo(evento.target.value)}
        />
      )}
    </DialogoDeFormulario>
  )
}
