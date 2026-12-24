import { useState } from 'react'
import { podePedirRelatorio, usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Campo } from '@/componentes/Campo'
import { DialogoDeFormulario } from '@/componentes/Dialogo'
import { usePedirRelatorio, useRelatorios } from './consultas'

/** Começa com o período do filtro do Histórico, se houver. */
type Periodo = { de: string; ate: string }

export function PedirRelatorio(periodo: Periodo) {
  const [aberto, setAberto] = useState(false)
  const { usuario } = usePorto()
  const { data } = useRelatorios()
  if (!podePedirRelatorio(usuario) || !data?.disponivel) return null
  return (
    <>
      <Botao onClick={() => setAberto(true)}>Gerar relatório</Botao>
      {aberto && <Janela {...periodo} aoFechar={() => setAberto(false)} />}
    </>
  )
}

function Janela({ aoFechar, ...inicial }: Periodo & { aoFechar: () => void }) {
  const { porto } = usePorto()
  const avisar = useAvisar()
  const pedir = usePedirRelatorio(porto.id)
  const [{ de, ate }, setPeriodo] = useState(inicial)
  const invertido = de !== '' && ate !== '' && ate < de
  return (
    <DialogoDeFormulario
      titulo="Gerar relatório"
      acao="Gerar"
      ocupado={pedir.isPending}
      desabilitado={!de || !ate || invertido}
      erro={pedir.error?.message}
      aoFechar={aoFechar}
      aoEnviar={() =>
        pedir.mutate(
          { de, ate },
          {
            onSuccess: () => {
              aoFechar()
              avisar('Relatório pedido. O sino avisa quando ficar pronto.')
            },
          },
        )
      }
    >
      <p>
        Uma planilha do Excel com todos os navios que chegaram ao {porto.nome} no período. Os outros
        filtros da tela não contam.
      </p>
      <div className="grid gap-4 sm:grid-cols-2">
        <Campo
          rotulo="Primeiro dia"
          type="date"
          value={de}
          onChange={(e) => setPeriodo({ de: e.target.value, ate })}
        />
        <Campo
          rotulo="Último dia"
          type="date"
          value={ate}
          erro={invertido ? 'Vem antes do primeiro dia.' : undefined}
          onChange={(e) => setPeriodo({ de, ate: e.target.value })}
        />
      </div>
    </DialogoDeFormulario>
  )
}
