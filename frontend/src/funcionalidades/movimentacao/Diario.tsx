import { t } from 'i18next'
import { useState } from 'react'
import type { Escala, EscalaDoHistorico, Evento } from '@/api/cliente'
import { usePodeOperar } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Campo } from '@/componentes/Campo'
import { Dialogo, DialogoDeFormulario } from '@/componentes/Dialogo'
import { Vazio } from '@/componentes/Estados'
import {
  doCampo,
  MOTIVOS_DE_PARADA,
  momento,
  nomeDoEvento,
  nomeDoMotivo,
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
    <Dialogo titulo={t('diario.titulo', { navio: escala.navio.nome })} aoFechar={aoFechar}>
      {escala.registros.length === 0 && (
        <Vazio>
          {'do_historico' in escala && escala.do_historico
            ? t('diario.dadosAbertos')
            : escala.anuncio
              ? t('diario.semHorario')
              : t('diario.antigo')}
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
              <strong className="font-semibold">{nomeDoEvento(registro.evento)}</strong>:{' '}
              {momento(registro.ocorrido_em)}
              {registro.corrige && (
                <span className="block text-sm text-suave">
                  {t('diario.correcao', { momento: momento(registro.corrige) })} {registro.motivo}
                </span>
              )}
              {registro.motivo && !registro.corrige && (
                <span className="block text-sm text-suave">
                  {t('diario.motivo', { motivo: descreverMotivo(registro.motivo) })}
                </span>
              )}
              <span className="block text-sm text-suave">
                {t(
                  registro.informado_pelo_porto ? 'diario.informadoPeloPorto' : 'diario.registrado',
                  { momento: momento(registro.registrado_em) },
                )}
              </span>
            </div>
            {podeOperar && emVigor.get(registro.evento) === i && (
              <Botao
                variante="secundario"
                tamanho="pequeno"
                aria-label={t('diario.corrigirEvento', { evento: nomeDoEvento(registro.evento) })}
                onClick={() => setCorrigindo({ evento: registro.evento, em: registro.ocorrido_em })}
              >
                {t('diario.corrigir')}
              </Botao>
            )}
          </li>
        ))}
      </ol>
      <div className="flex justify-end">
        <Botao variante="secundario" onClick={aoFechar}>
          {t('geral.fechar')}
        </Botao>
      </div>
    </Dialogo>
  )
}

/** O motivo de uma parada vem de uma lista; os outros são o texto que alguém escreveu. */
function descreverMotivo(motivo: string): string {
  const parada = MOTIVOS_DE_PARADA.find((nome) => nome === motivo)
  return parada ? nomeDoMotivo(parada) : motivo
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
      {t(abaixo_da_minima ? 'diario.abaixo' : 'diario.dentro', {
        realizada: volume(realizada_por_dia, carga.tipo, volume_estimado),
        minima: volume(minima_por_dia, carga.tipo),
      })}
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
      titulo={t('diario.corrigirTitulo', {
        evento: nomeDoEvento(evento).toLowerCase(),
        navio: escala.navio.nome,
      })}
      acao={t('diario.salvarCorrecao')}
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
              avisar(t('diario.corrigido'))
            },
          },
        )
      }
    >
      <Campo
        rotulo={t('geral.dataEHora')}
        type="datetime-local"
        value={quando}
        onChange={(e) => setQuando(e.target.value)}
      />
      <Campo
        rotulo={t('geral.motivo')}
        dica={t('diario.dica')}
        maxLength={100}
        value={motivo}
        onChange={(e) => setMotivo(e.target.value)}
      />
    </DialogoDeFormulario>
  )
}
