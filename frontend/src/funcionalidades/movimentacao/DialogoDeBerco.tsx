import { useState } from 'react'
import type { EscalaAtracada, EscalaNaFila, Painel } from '@/api/cliente'
import { useAvisar } from '@/componentes/Avisos'
import { Campo, Selecao } from '@/componentes/Campo'
import { DialogoDeFormulario } from '@/componentes/Dialogo'
import { comprimento, doCampo, EVENTOS, nomeDoBerco, paraCampo } from '@/componentes/formatos'
import { useAtracar, useMudarDeBerco } from './consultas'

type Props = {
  escala: EscalaNaFila | EscalaAtracada
  painel: Painel
  aoFechar: () => void
}

const inteiro = (valor: string) => (valor === '' ? null : Number(valor))

/** Atracação ou mudança de berço. A API já informa quais berços livres aceitam o navio. */
export function DialogoDeBerco({ escala, painel, aoFechar }: Props) {
  const { bercos, sugestao, porto } = painel
  const avisar = useAvisar()
  const atracar = useAtracar(porto.id)
  const mudar = useMudarDeBerco(porto.id)
  const naFila = 'exige_motivo_em' in escala ? escala : undefined
  const pedido = naFila ? atracar : mudar
  const { nome, acao } = EVENTOS[naFila ? 'ATRACACAO' : 'MUDANCA_DE_BERCO']

  const sugerida = sugestao?.escala_id === escala.id ? sugestao : undefined
  const opcoes = bercos.filter((berco) => escala.bercos_livres.includes(berco.id))
  const [escolhido, setEscolhido] = useState(sugerida?.berco_id ?? opcoes[0]?.id ?? '')
  const [quando, setQuando] = useState(() => paraCampo(new Date()))
  const [praticos, setPraticos] = useState(String(escala.manobra_minima.praticos))
  const [rebocadores, setRebocadores] = useState(String(escala.manobra_minima.rebocadores ?? ''))
  const [motivo, setMotivo] = useState('')
  // A fila pode ser recarregada com a janela aberta e tirar o berço da lista
  const bercoId = opcoes.some((b) => b.id === escolhido) ? escolhido : (opcoes[0]?.id ?? '')
  const pedeMotivo = !naFila || naFila.exige_motivo_em.includes(bercoId)

  const enviar = () => {
    const manobra = {
      berco_id: bercoId,
      ocorrido_em: doCampo(quando),
      praticos: inteiro(praticos),
      rebocadores: inteiro(rebocadores),
    }
    const onSuccess = () => {
      aoFechar()
      const berco = bercos.find((b) => b.id === bercoId)?.identificador
      avisar(
        `${escala.navio.nome} ${naFila ? 'atracou no' : 'mudou para o'} ${nomeDoBerco(berco ?? '')}.`,
      )
    }
    if (naFila) {
      const politica = sugerida?.berco_id === bercoId ? sugerida.politica : undefined
      atracar.mutate(
        { ...manobra, escala_id: escala.id, politica, motivo: pedeMotivo ? motivo : undefined },
        { onSuccess },
      )
    } else {
      mudar.mutate({ ...manobra, id: escala.id, motivo }, { onSuccess })
    }
  }

  return (
    <DialogoDeFormulario
      titulo={naFila ? `Atracar ${escala.navio.nome}` : `Mudar ${escala.navio.nome} de berço`}
      acao={acao}
      ocupado={pedido.isPending}
      desabilitado={!bercoId || !quando || (pedeMotivo && !motivo.trim())}
      erro={pedido.error?.message}
      aoFechar={aoFechar}
      aoEnviar={enviar}
    >
      <Selecao
        rotulo="Berço"
        value={bercoId}
        onChange={(evento) => setEscolhido(evento.target.value)}
        dica={
          opcoes.length > 0
            ? `Só aparecem os berços livres que aceitam a carga, o calado e o comprimento do navio (${comprimento(escala.navio.comprimento_m).toLowerCase()}).`
            : 'Nenhum berço livre aceita este navio agora.'
        }
      >
        {opcoes.map((berco) => (
          <option key={berco.id} value={berco.id}>
            {berco.identificador}
            {berco.comprimento_max_m && `, até ${comprimento(berco.comprimento_max_m)}`}
          </option>
        ))}
      </Selecao>
      <Campo
        rotulo={`Data e hora da ${nome.toLowerCase()}`}
        type="datetime-local"
        value={quando}
        onChange={(evento) => setQuando(evento.target.value)}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <Campo
          rotulo="Práticos"
          dica={`Mínimo para este navio: ${escala.manobra_minima.praticos}.`}
          type="number"
          min={0}
          value={praticos}
          onChange={(evento) => setPraticos(evento.target.value)}
        />
        <Campo
          rotulo="Rebocadores"
          dica={
            escala.manobra_minima.rebocadores === null
              ? 'Informe a arqueação bruta do navio para ver a referência.'
              : `Referência para este navio: ${escala.manobra_minima.rebocadores}.`
          }
          type="number"
          min={0}
          value={rebocadores}
          onChange={(evento) => setRebocadores(evento.target.value)}
        />
      </div>
      {pedeMotivo && (
        <Campo
          rotulo={naFila ? 'Motivo para atracar fora da ordem' : 'Motivo da mudança'}
          dica={
            naFila
              ? 'Há navio à frente na fila que pode usar este berço agora. O motivo fica no diário.'
              : 'Fica no diário do navio.'
          }
          maxLength={100}
          value={motivo}
          onChange={(evento) => setMotivo(evento.target.value)}
        />
      )}
    </DialogoDeFormulario>
  )
}
