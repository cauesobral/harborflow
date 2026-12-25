import { t } from 'i18next'
import { useState } from 'react'
import type { EscalaNaFila, Painel } from '@/api/cliente'
import { usePodeOperar } from '@/app/porto'
import { Botao } from '@/componentes/Botao'
import { Vazio } from '@/componentes/Estados'
import {
  acaoDoEvento,
  comprimento,
  enumerar,
  horas,
  metros,
  nomeDaCarga,
  nomeDoAnuente,
  nomeDoTipoDeAtracacao,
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
        <h2 id="titulo-da-fila">{t('fila.titulo', { count: fila.length })}</h2>
        {mare && fila.length > 0 && (
          <p className="text-suave">
            {t('fila.linhaLaranja', { calado: metros(mare.calado_maximo_m) })}
          </p>
        )}
      </div>
      {fila.length === 0 && <Vazio>{t('fila.vazia')}</Vazio>}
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
          {inteira ? t('fila.soOsPrimeiros') : t('fila.inteira')}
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
              {nomeDoTipoDeAtracacao(escala.tipo_de_atracacao)}.{' '}
            </strong>
          )}
          {navio.comprimento_m === null
            ? t('fila.semComprimento')
            : comprimento(navio.comprimento_m)}
          {carga.destino && t('fila.destino', { destino: carga.destino })}
        </span>
      </div>
      <div className="col-start-2 lg:col-start-auto">
        {nomeDaCarga(carga.tipo)}
        <span className="block text-sm text-suave">
          {volume(carga.volume, carga.tipo, escala.volume_estimado)}
        </span>
      </div>
      <Calado valor={calado_m} total={escalaMaxima} maximo={caladoMaximo} />
      <span className="col-start-2 lg:col-start-auto">
        <span className="sr-only">{t('fila.operacao')} </span>
        {horas(escala.tempo_estimado_h)}
        <span className="text-sm text-suave"> {t('fila.estimado')}</span>
      </span>
      <div className="col-start-3 row-start-1 justify-self-end text-right lg:col-start-6 lg:justify-self-start lg:text-left">
        {motivo ? (
          <span className={motivo.passageiro ? 'text-suave' : 'font-semibold text-erro'}>
            {motivo.texto}
          </span>
        ) : !podeOperar ? (
          <span>{t('fila.podeAtracar')}</span>
        ) : (
          <Botao
            variante="secundario"
            tamanho="pequeno"
            aria-label={t('sugestao.atracar', { navio: navio.nome })}
            onClick={aoAtracar}
          >
            {acaoDoEvento('ATRACACAO')}
          </Botao>
        )}
        {!motivo && escala.risco !== 'NORMAL' && (
          <span className="block text-sm text-suave">
            {escala.risco === 'ATENCAO' ? t('fila.comAtencao') : t('fila.riscoNaoAvaliado')}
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
    return <span className="col-start-2 text-suave lg:col-start-auto">{t('fila.semCalado')}</span>
  }
  const excede = maximo !== undefined && valor > maximo
  return (
    <div className="relative col-span-2 col-start-2 h-6 rounded-r-sm bg-agua lg:col-span-1 lg:col-start-auto">
      <div
        className={`h-full ${excede ? 'bg-erro' : 'bg-marrom'}`}
        style={{ width: `${(valor / total) * 100}%` }}
      />
      <span className="absolute inset-y-0 left-2 font-semibold text-sm/6 text-white">
        <span className="sr-only">{t('fila.calado')} </span>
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
    return { texto: t('fila.faltamMedidas'), passageiro: true }
  }
  if (!escala.cabe_no_porto) return { texto: t('fila.semBerco'), passageiro: false }
  if (escala.bloqueios.includes('CLIMA')) {
    return { texto: t('fila.ventoImpede'), passageiro: false }
  }
  if (escala.bloqueios.includes('MARE')) return { texto: t('fila.caladoAlto'), passageiro: false }
  if (escala.a_completar) return { texto: t('fila.faltaCapacidade'), passageiro: true }
  if (escala.anuencias_pendentes.length > 0) {
    const orgaos = escala.anuencias_pendentes.map((orgao) => nomeDoAnuente(orgao))
    const texto =
      orgaos.length > 2 ? t('fila.anuencias', { total: orgaos.length }) : enumerar(orgaos)
    return { texto: t('fila.faltaLiberar', { orgaos: texto }), passageiro: true }
  }
  if (escala.bercos_livres.length === 0) return { texto: t('fila.esperaBerco'), passageiro: true }
  return undefined
}
