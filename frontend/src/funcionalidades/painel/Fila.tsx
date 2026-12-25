import { useState } from 'react'
import type { EscalaNaFila, Painel } from '@/api/cliente'
import { usePodeOperar } from '@/app/porto'
import { Botao } from '@/componentes/Botao'
import { Vazio } from '@/componentes/Estados'
import {
  ANUENTES,
  CARGAS,
  comprimento,
  horas,
  metros,
  TIPOS_DE_ATRACACAO,
  volume,
} from '@/componentes/formatos'

const PRIMEIROS = 8

type Props = { painel: Painel; aoAtracar: (escala: EscalaNaFila) => void }

export function Fila({ painel, aoAtracar }: Props) {
  const [inteira, setInteira] = useState(false)
  const { fila, mare } = painel
  const calados = fila.map((escala) => escala.calado_m ?? 0)
  const escalaMaxima = Math.max(...calados, mare?.calado_maximo_m ?? 0) * 1.05

  return (
    <section aria-labelledby="titulo-da-fila" className="mx-auto max-w-7xl px-5 pb-12">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-4">
        <h2 id="titulo-da-fila">
          {fila.length === 1 ? '1 navio na fila' : `${fila.length} navios na fila`}
        </h2>
        {mare && fila.length > 0 && (
          <p className="text-suave">
            A linha laranja marca o maior calado que passa agora: {metros(mare.calado_maximo_m)}
          </p>
        )}
      </div>
      {fila.length === 0 && <Vazio>Nenhum navio espera atracação.</Vazio>}
      <ol>
        {(inteira ? fila : fila.slice(0, PRIMEIROS)).map((escala, i) => (
          <Linha
            key={escala.id}
            posicao={i + 1}
            escala={escala}
            escalaMaxima={escalaMaxima}
            caladoMaximo={mare?.calado_maximo_m}
            aoAtracar={() => aoAtracar(escala)}
          />
        ))}
      </ol>
      {fila.length > PRIMEIROS && (
        <Botao variante="secundario" className="mt-4" onClick={() => setInteira(!inteira)}>
          {inteira ? 'Mostrar só os primeiros' : 'Mostrar a fila inteira'}
        </Botao>
      )}
    </section>
  )
}

function Linha({
  posicao,
  escala,
  escalaMaxima,
  caladoMaximo,
  aoAtracar,
}: {
  posicao: number
  escala: EscalaNaFila
  escalaMaxima: number
  caladoMaximo?: number
  aoAtracar: () => void
}) {
  const { navio, carga, calado_m } = escala
  const podeOperar = usePodeOperar()
  const motivo = impedimento(escala)
  return (
    <li className="grid grid-cols-[1.75rem_1fr_auto] items-center gap-x-4 gap-y-2 border-linha border-t py-2.5 lg:grid-cols-[1.75rem_1.3fr_1fr_1.6fr_5rem_10rem]">
      <span>{posicao}</span>
      <div>
        <h3 className="text-lg">{navio.nome}</h3>
        <span className="text-sm text-suave">
          {escala.tipo_de_atracacao !== 'SEQUENCIAL' && (
            <strong className="font-semibold text-tinta">
              {TIPOS_DE_ATRACACAO[escala.tipo_de_atracacao]}.{' '}
            </strong>
          )}
          {navio.comprimento_m === null
            ? 'Comprimento não informado'
            : comprimento(navio.comprimento_m)}
          {carga.destino && `, para ${carga.destino}`}
        </span>
      </div>
      <div className="col-start-2 lg:col-start-auto">
        {CARGAS[carga.tipo]}
        <span className="block text-sm text-suave">
          {volume(carga.volume, carga.tipo, escala.volume_estimado)}
        </span>
      </div>
      <Calado valor={calado_m} total={escalaMaxima} maximo={caladoMaximo} />
      <span className="col-start-2 lg:col-start-auto">
        <span className="sr-only">Operação: </span>
        {horas(escala.tempo_estimado_h)}
        <span className="text-sm text-suave"> (estimado)</span>
      </span>
      <div className="col-start-3 row-start-1 justify-self-end text-right lg:col-start-6 lg:justify-self-start lg:text-left">
        {motivo ? (
          <span className={motivo.passageiro ? 'text-suave' : 'font-semibold text-erro'}>
            {motivo.texto}
          </span>
        ) : !podeOperar ? (
          <span>Pode atracar</span>
        ) : (
          <Botao
            variante="secundario"
            tamanho="pequeno"
            aria-label={`Atracar ${navio.nome}`}
            onClick={aoAtracar}
          >
            Atracar
          </Botao>
        )}
        {!motivo && escala.risco !== 'NORMAL' && (
          <span className="block text-sm text-suave">
            {escala.risco === 'ATENCAO' ? 'Com atenção ao vento e à maré' : 'Risco não avaliado'}
          </span>
        )}
      </div>
    </li>
  )
}

function Calado({
  valor,
  total,
  maximo,
}: {
  valor: number | null
  total: number
  maximo?: number
}) {
  if (valor === null) {
    return <span className="col-start-2 text-suave lg:col-start-auto">Calado não informado</span>
  }
  const excede = maximo !== undefined && valor > maximo
  return (
    <div className="relative col-span-2 col-start-2 h-6 rounded-r-sm bg-agua lg:col-span-1 lg:col-start-auto">
      <div
        className={`h-full ${excede ? 'bg-erro' : 'bg-marrom'}`}
        style={{ width: `${(valor / total) * 100}%` }}
      />
      <span className="absolute inset-y-0 left-2 font-semibold text-sm/6 text-white">
        <span className="sr-only">Calado: </span>
        {metros(valor)}
      </span>
      {maximo !== undefined && (
        <div
          className="-inset-y-1 absolute w-0.75 bg-laranja"
          style={{ left: `${(maximo / total) * 100}%` }}
        />
      )}
    </div>
  )
}

export function impedimento(
  escala: EscalaNaFila,
): { texto: string; passageiro: boolean } | undefined {
  if (escala.calado_m === null || escala.navio.comprimento_m === null) {
    return { texto: 'Faltam medidas do navio', passageiro: true }
  }
  if (!escala.cabe_no_porto) return { texto: 'Sem berço compatível', passageiro: false }
  if (escala.bloqueios.includes('CLIMA')) {
    return { texto: 'Vento impede atracar', passageiro: false }
  }
  if (escala.bloqueios.includes('MARE')) return { texto: 'Calado alto demais', passageiro: false }
  if (escala.a_completar) return { texto: 'Falta informar a capacidade', passageiro: true }
  if (escala.anuencias_pendentes.length > 0) {
    const orgaos = escala.anuencias_pendentes.map((orgao) => ANUENTES[orgao])
    const texto = orgaos.length > 2 ? `${orgaos.length} anuências` : orgaos.join(' e ')
    return { texto: `Falta liberar: ${texto}`, passageiro: true }
  }
  if (escala.bercos_livres.length === 0) return { texto: 'Espera um berço', passageiro: true }
  return undefined
}
