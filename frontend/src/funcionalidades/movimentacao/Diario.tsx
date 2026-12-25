import { useState } from 'react'
import type { Escala, EscalaDoHistorico, Evento, MotivoDaParada } from '@/api/cliente'
import { usePodeOperar } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Campo } from '@/componentes/Campo'
import { Dialogo, DialogoDeFormulario } from '@/componentes/Dialogo'
import { Vazio } from '@/componentes/Estados'
import {
  doCampo,
  EVENTOS,
  MOTIVOS_DE_PARADA,
  momento,
  paraCampo,
  volume,
} from '@/componentes/formatos'
import { useCorrigir } from './consultas'

type Props = { escala: Escala | EscalaDoHistorico; portoId: string; aoFechar: () => void }

/** Tudo o que foi registrado sobre o navio, com as correções. */
export function Diario({ escala, portoId, aoFechar }: Props) {
  const podeOperar = usePodeOperar()
  const [corrigindo, setCorrigindo] = useState<{ evento: Evento; em: string } | null>(null)
  if (corrigindo) {
    return (
      <Correcao
        escala={escala}
        portoId={portoId}
        {...corrigindo}
        aoFechar={() => setCorrigindo(null)}
        aoSalvar={aoFechar}
      />
    )
  }
  // Só o horário em vigor de cada evento pode ser corrigido
  const emVigor = new Map(escala.registros.map((registro, i) => [registro.evento, i]))
  return (
    <Dialogo titulo={`Diário do ${escala.navio.nome}`} aoFechar={aoFechar}>
      {escala.registros.length === 0 && (
        <Vazio>
          {'do_historico' in escala && escala.do_historico
            ? 'Este navio veio dos dados abertos, que não têm um diário. Os horários estão na lista.'
            : escala.anuncio
              ? 'O porto ainda não informou nenhum horário deste navio.'
              : 'Este navio entrou no sistema antes de existir o diário.'}
        </Vazio>
      )}
      <Produtividade escala={escala} />
      <ol className="mb-5">
        {escala.registros.map((registro, i) => (
          <li
            key={`${registro.evento} ${registro.ocorrido_em} ${registro.registrado_em}`}
            className="flex flex-wrap items-center justify-between gap-3 border-linha border-t py-2.5"
          >
            <div>
              <strong className="font-semibold">{EVENTOS[registro.evento].nome}</strong>:{' '}
              {momento(registro.ocorrido_em)}
              {registro.corrige && (
                <span className="block text-sm text-suave">
                  Correção: antes era {momento(registro.corrige)}. {registro.motivo}
                </span>
              )}
              {registro.motivo && !registro.corrige && (
                <span className="block text-sm text-suave">
                  Motivo: {MOTIVOS_DE_PARADA[registro.motivo as MotivoDaParada] ?? registro.motivo}
                </span>
              )}
              <span className="block text-sm text-suave">
                {registro.informado_pelo_porto ? 'Informado pelo porto, lido' : 'Registrado'} em{' '}
                {momento(registro.registrado_em)}
              </span>
            </div>
            {podeOperar && emVigor.get(registro.evento) === i && (
              <Botao
                variante="secundario"
                tamanho="pequeno"
                aria-label={`Corrigir ${EVENTOS[registro.evento].nome}`}
                onClick={() => setCorrigindo({ evento: registro.evento, em: registro.ocorrido_em })}
              >
                Corrigir
              </Botao>
            )}
          </li>
        ))}
      </ol>
      <div className="flex justify-end">
        <Botao variante="secundario" onClick={aoFechar}>
          Fechar
        </Botao>
      </div>
    </Dialogo>
  )
}

function Produtividade({
  escala: { produtividade, carga, volume_estimado },
}: {
  escala: Escala | EscalaDoHistorico
}) {
  if (!produtividade?.realizada_por_dia || !carga.tipo) return null
  const { realizada_por_dia, minima_por_dia, abaixo_da_minima } = produtividade
  return (
    <p className={`mb-3 ${abaixo_da_minima ? 'font-semibold text-erro' : ''}`}>
      Produtividade de {volume(realizada_por_dia, carga.tipo, volume_estimado)} por dia,{' '}
      {abaixo_da_minima ? 'abaixo' : 'dentro'} da mínima de {volume(minima_por_dia, carga.tipo)}.
    </p>
  )
}

function Correcao({
  escala,
  portoId,
  evento,
  em,
  aoFechar,
  aoSalvar,
}: Props & { evento: Evento; em: string; aoSalvar: () => void }) {
  const avisar = useAvisar()
  const corrigir = useCorrigir(portoId)
  const [quando, setQuando] = useState(() => paraCampo(new Date(em)))
  const [motivo, setMotivo] = useState('')
  return (
    <DialogoDeFormulario
      titulo={`Corrigir ${EVENTOS[evento].nome.toLowerCase()} do ${escala.navio.nome}`}
      acao="Salvar correção"
      ocupado={corrigir.isPending}
      desabilitado={!quando || !motivo.trim()}
      erro={corrigir.error?.message}
      aoFechar={aoFechar}
      aoEnviar={() =>
        corrigir.mutate(
          { id: escala.id, evento, ocorrido_em: doCampo(quando), motivo },
          {
            onSuccess: () => {
              aoSalvar()
              avisar('Horário corrigido.')
            },
          },
        )
      }
    >
      <Campo
        rotulo="Data e hora"
        type="datetime-local"
        value={quando}
        onChange={(e) => setQuando(e.target.value)}
      />
      <Campo
        rotulo="Motivo"
        dica="O horário anterior continua no diário."
        maxLength={100}
        value={motivo}
        onChange={(e) => setMotivo(e.target.value)}
      />
    </DialogoDeFormulario>
  )
}
