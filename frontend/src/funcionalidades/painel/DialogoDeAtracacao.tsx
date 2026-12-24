import { useState } from 'react'
import type { Berco, EscalaNaFila } from '@/api/cliente'
import { Botao } from '@/componentes/Botao'
import { MensagemDeErro, Selecao } from '@/componentes/Campo'
import { Dialogo } from '@/componentes/Dialogo'
import { comprimento } from '@/componentes/formatos'

type Props = {
  escala: EscalaNaFila
  bercos: Berco[]
  ocupado: boolean
  erro?: string
  aoAtracar: (bercoId: string) => void
  aoFechar: () => void
}

/** Escolha manual do berço. A API já informa quais berços livres aceitam o navio. */
export function DialogoDeAtracacao(props: Props) {
  const { escala, bercos, ocupado, erro, aoAtracar, aoFechar } = props
  const opcoes = bercos.filter((berco) => escala.bercos_livres.includes(berco.id))
  const [escolhido, setEscolhido] = useState(opcoes[0]?.id ?? '')
  // A fila pode ser recarregada com a janela aberta e tirar o berço da lista
  const bercoId = opcoes.some((b) => b.id === escolhido) ? escolhido : (opcoes[0]?.id ?? '')

  return (
    <Dialogo titulo={`Atracar ${escala.navio.nome}`} aoFechar={aoFechar}>
      <form
        className="grid gap-5"
        onSubmit={(evento) => {
          evento.preventDefault()
          aoAtracar(bercoId)
        }}
      >
        <Selecao
          rotulo="Berço"
          value={bercoId}
          onChange={(evento) => setEscolhido(evento.target.value)}
          dica={
            opcoes.length > 0
              ? `Só aparecem os berços livres que aceitam a carga e os ${comprimento(escala.navio.comprimento_m)} do navio.`
              : 'Nenhum berço livre aceita este navio agora.'
          }
        >
          {opcoes.map((berco) => (
            <option key={berco.id} value={berco.id}>
              {berco.identificador}, até {comprimento(berco.comprimento_max_m)}
            </option>
          ))}
        </Selecao>
        <MensagemDeErro>{erro}</MensagemDeErro>
        <div className="flex flex-wrap justify-end gap-3">
          <Botao variante="secundario" onClick={aoFechar}>
            Voltar
          </Botao>
          <Botao type="submit" ocupado={ocupado} disabled={!bercoId}>
            Atracar
          </Botao>
        </div>
      </form>
    </Dialogo>
  )
}
