import { t } from 'i18next'
import { useState } from 'react'
import { usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Campo } from '@/componentes/Campo'
import { DialogoDeFormulario } from '@/componentes/Dialogo'
import { invertido } from '@/funcionalidades/historico/filtros'
import { usePedirRelatorio, useRelatorios } from './consultas'

/** Começa com o período do filtro do Histórico, se houver. */
type Periodo = { de: string; ate: string }

export function PedirRelatorio(periodo: Periodo) {
  const [aberto, setAberto] = useState(false)
  const { usuario } = usePorto()
  const { data } = useRelatorios(usuario)
  if (!data?.disponivel) return null
  return (
    <>
      <Botao onClick={() => setAberto(true)}>{t('relatorios.pedir')}</Botao>
      {aberto && <Janela {...periodo} aoFechar={() => setAberto(false)} />}
    </>
  )
}

function Janela({ aoFechar, ...inicial }: Periodo & { aoFechar: () => void }) {
  const { porto } = usePorto()
  const avisar = useAvisar()
  const pedir = usePedirRelatorio(porto.id)
  const [{ de, ate }, setPeriodo] = useState(inicial)
  const invalido = invertido({ de, ate })
  return (
    <DialogoDeFormulario
      titulo={t('relatorios.pedir')}
      acao={t('relatorios.gerar')}
      ocupado={pedir.isPending}
      desabilitado={!de || !ate || invalido}
      erro={pedir.error?.message}
      aoFechar={aoFechar}
      aoEnviar={() =>
        pedir.mutate(
          { de, ate },
          {
            onSuccess: () => {
              aoFechar()
              avisar(t('relatorios.pedido'))
            },
          },
        )
      }
    >
      <p>{t('relatorios.explicacao', { porto: porto.nome })}</p>
      <div className="grid gap-4 sm:grid-cols-2">
        <Campo
          rotulo={t('relatorios.primeiroDia')}
          type="date"
          value={de}
          onChange={(e) => setPeriodo({ de: e.target.value, ate })}
        />
        <Campo
          rotulo={t('relatorios.ultimoDia')}
          type="date"
          value={ate}
          erro={invalido ? t('relatorios.invertido') : undefined}
          onChange={(e) => setPeriodo({ de, ate: e.target.value })}
        />
      </div>
    </DialogoDeFormulario>
  )
}
