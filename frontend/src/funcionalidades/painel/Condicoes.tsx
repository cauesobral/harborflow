import type { Painel } from '@/api/cliente'
import { CARGAS, decimal, metros, metrosExatos, momento } from '@/componentes/formatos'

const ALERTA = { BAIXO: '', MEDIO: 'Atenção', ALTO: 'Alerta' } as const

export function Condicoes({ painel }: { painel: Painel }) {
  const { clima, mare, porto } = painel
  const consultas = [clima?.obtido_em, mare?.obtido_em]
    .filter((d) => d !== undefined)
    .sort((a, b) => a.localeCompare(b))

  return (
    <section aria-label="Condições do porto" className="mx-auto max-w-7xl px-5 py-6">
      <dl className="grid grid-cols-2 gap-5 lg:grid-cols-4">
        <Medida
          nome="Maré"
          valor={mare && metrosExatos(mare.altura_m)}
          alerta={mare ? ALERTA[mare.nivel] : ''}
          nota={`alerta abaixo de ${metros(porto.limites.mare_minima_m)}`}
        />
        <Medida
          nome="Maior calado que passa"
          valor={mare && metros(mare.calado_maximo_m)}
          nota={mare ? `com ${metrosExatos(mare.profundidade_disponivel_m)} de profundidade` : ''}
        />
        <Medida
          nome="Vento"
          valor={clima && `${decimal(clima.vento_ms)} m/s`}
          alerta={clima && clima.vento_ms >= porto.limites.vento_critico_ms ? 'Alerta' : ''}
          nota={`limite do porto: ${decimal(porto.limites.vento_critico_ms)} m/s`}
        />
        <Medida
          nome="Chuva"
          valor={clima && `${decimal(clima.chuva_mm)} mm`}
          alerta={clima && clima.cargas_paradas.length > 0 ? 'Alerta' : ''}
          nota={
            clima && clima.cargas_paradas.length > 0
              ? `operação parada: ${clima.cargas_paradas.map((c) => CARGAS[c].toLowerCase()).join(', ')}`
              : `granel sólido para com ${decimal(porto.limites.chuva_critica_mm)} mm`
          }
        />
      </dl>
      <p className="mt-4 text-sm text-suave">
        {consultas[0] && `Previsão obtida em ${momento(consultas[0])}. `}
        Dados da{' '}
        <a className="underline" href="https://open-meteo.com/">
          Open-Meteo
        </a>
        , apenas para demonstração.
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
        <span className="font-bold font-titulo text-2xl">{valor ?? 'Não avaliado'}</span>
        {alerta && <span className="ml-2 font-semibold text-erro">{alerta}</span>}
        <span className="block text-sm text-suave">{valor ? nota : 'previsão indisponível'}</span>
      </dd>
    </div>
  )
}
