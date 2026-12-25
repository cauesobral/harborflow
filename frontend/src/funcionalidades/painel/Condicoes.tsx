import { t } from 'i18next'
import { Trans } from 'react-i18next'
import { Link } from 'react-router'
import type { Painel } from '@/api/cliente'
import {
  decimal,
  enumerar,
  metros,
  metrosExatos,
  momento,
  nomeDaCarga,
} from '@/componentes/formatos'

function alertaDaMare(nivel: 'BAIXO' | 'MEDIO' | 'ALTO'): string {
  if (nivel === 'BAIXO') return ''
  return nivel === 'MEDIO' ? t('condicoes.atencao') : t('condicoes.alerta')
}

export function Condicoes({ painel }: { painel: Painel }) {
  const { clima, mare, porto } = painel
  const consultas = [clima?.obtido_em, mare?.obtido_em]
    .filter((d) => d !== undefined)
    .sort((a, b) => a.localeCompare(b))

  return (
    <section aria-label={t('condicoes.titulo')} className="px-5 py-6">
      <dl className="grid grid-cols-2 gap-5 lg:grid-cols-4">
        <Medida
          nome={t('condicoes.mare')}
          valor={mare && metrosExatos(mare.altura_m)}
          alerta={mare ? alertaDaMare(mare.nivel) : ''}
          nota={t('condicoes.notaDaMare', { limite: metros(porto.limites.mare_minima_m) })}
        />
        <Medida
          nome={t('condicoes.maiorCalado')}
          valor={mare && metros(mare.calado_maximo_m)}
          nota={
            mare
              ? t('condicoes.notaDoCalado', {
                  profundidade: metrosExatos(mare.profundidade_disponivel_m),
                })
              : ''
          }
        />
        <Medida
          nome={t('geral.vento')}
          valor={clima && t('formatos.metrosPorSegundo', { valor: decimal(clima.vento_ms) })}
          alerta={
            clima && clima.vento_ms >= porto.limites.vento_critico_ms ? t('condicoes.alerta') : ''
          }
          nota={t('condicoes.notaDoVento', { limite: decimal(porto.limites.vento_critico_ms) })}
        />
        <Medida
          nome={t('geral.chuva')}
          valor={clima && t('formatos.milimetros', { valor: decimal(clima.chuva_mm) })}
          alerta={clima && clima.cargas_paradas.length > 0 ? t('condicoes.alerta') : ''}
          nota={
            clima && clima.cargas_paradas.length > 0
              ? t('condicoes.operacaoParada', {
                  cargas: enumerar(clima.cargas_paradas.map((c) => nomeDaCarga(c).toLowerCase())),
                })
              : t('condicoes.notaDaChuva', { limite: decimal(porto.limites.chuva_critica_mm) })
          }
        />
      </dl>
      <p className="mt-4 text-sm text-suave">
        {consultas[0] && `${t('condicoes.obtidaEm', { momento: momento(consultas[0]) })} `}
        <Trans
          i18nKey="condicoes.fonte"
          components={{
            fonte: <Link className="underline" to="https://open-meteo.com/" />,
          }}
        />
      </p>
    </section>
  )
}

type MedidaProps = { nome: string; valor: string | null; nota: string; alerta?: string }

function Medida({ nome, valor, nota, alerta }: MedidaProps) {
  return (
    <div>
      <dt className="text-suave">{nome}</dt>
      <dd>
        <span className="font-bold font-titulo text-2xl">
          {valor ?? t('condicoes.naoAvaliado')}
        </span>
        {alerta && <span className="ms-2 font-semibold text-erro">{alerta}</span>}
        <span className="block text-sm text-suave">
          {valor ? nota : t('condicoes.indisponivel')}
        </span>
      </dd>
    </div>
  )
}
