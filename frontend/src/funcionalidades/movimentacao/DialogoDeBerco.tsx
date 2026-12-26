import { t } from 'i18next'
import { useState } from 'react'
import { Link } from 'react-router'
import type { EscalaAtracada, EscalaNaFila, Painel } from '@/api/cliente'
import { useAvisar } from '@/componentes/Avisos'
import { Campo, Selecao } from '@/componentes/Campo'
import { DialogoDeFormulario } from '@/componentes/Dialogo'
import {
  acaoDoEvento,
  comprimento,
  doCampo,
  enumerar,
  nomeDoAnuente,
  nomeDoBerco,
  paraCampo,
} from '@/componentes/formatos'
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
  const evento = naFila ? 'ATRACACAO' : 'MUDANCA_DE_BERCO'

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

  // O servidor recusaria a atracação: a janela avisa antes de alguém preencher tudo
  const faltas = naFila
    ? [
        naFila.a_completar && t('atracacao.faltamDados'),
        naFila.anuencias_pendentes.length > 0 &&
          t('fila.faltaLiberar', {
            orgaos: enumerar(naFila.anuencias_pendentes.map((orgao) => nomeDoAnuente(orgao))),
          }),
      ].filter(Boolean)
    : []

  const enviar = () => {
    const manobra = {
      berco_id: bercoId,
      ocorrido_em: doCampo(quando),
      praticos: inteiro(praticos),
      rebocadores: inteiro(rebocadores),
    }
    const onSuccess = () => {
      aoFechar()
      const identificador = bercos.find((b) => b.id === bercoId)?.identificador
      const nomes = { navio: escala.navio.nome, berco: nomeDoBerco(identificador ?? '') }
      avisar(naFila ? t('atracacao.atracou', nomes) : t('atracacao.mudou', nomes))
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
      titulo={t(naFila ? 'sugestao.atracar' : 'atracacao.mudar', { navio: escala.navio.nome })}
      acao={acaoDoEvento(evento)}
      ocupado={pedido.isPending}
      desabilitado={faltas.length > 0 || !bercoId || !quando || (pedeMotivo && !motivo.trim())}
      erro={pedido.error?.message}
      aoFechar={aoFechar}
      aoEnviar={enviar}
    >
      {faltas.length > 0 && (
        <div className="text-erro">
          {faltas.map((falta) => (
            <p key={String(falta)} className="font-semibold">
              {falta}
            </p>
          ))}
          <Link className="underline" to={`/portos/${porto.id}/navios`}>
            {t('atracacao.completar')}
          </Link>
        </div>
      )}
      <Selecao
        rotulo={t('geral.berco')}
        value={bercoId}
        onChange={(evento) => setEscolhido(evento.target.value)}
        dica={
          opcoes.length > 0
            ? t('atracacao.soCompativeis', {
                comprimento: comprimento(escala.navio.comprimento_m).toLowerCase(),
              })
            : t('atracacao.nenhumBerco')
        }
      >
        {opcoes.map((berco) => (
          <option key={berco.id} value={berco.id}>
            {berco.identificador}
            {berco.comprimento_max_m &&
              t('atracacao.ate', { comprimento: comprimento(berco.comprimento_max_m) })}
          </option>
        ))}
      </Selecao>
      <Campo
        rotulo={t(`atracacao.quando.${evento}`)}
        type="datetime-local"
        value={quando}
        onChange={(evento) => setQuando(evento.target.value)}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <Campo
          rotulo={t('atracacao.praticos')}
          dica={t('atracacao.minimo', { minimo: escala.manobra_minima.praticos })}
          type="number"
          min={0}
          value={praticos}
          onChange={(evento) => setPraticos(evento.target.value)}
        />
        <Campo
          rotulo={t('atracacao.rebocadores')}
          dica={
            escala.manobra_minima.rebocadores === null
              ? t('atracacao.semArqueacao')
              : t('atracacao.referencia', { total: escala.manobra_minima.rebocadores })
          }
          type="number"
          min={0}
          value={rebocadores}
          onChange={(evento) => setRebocadores(evento.target.value)}
        />
      </div>
      {pedeMotivo && (
        <Campo
          rotulo={naFila ? t('atracacao.motivoForaDaOrdem') : t('atracacao.motivoDaMudanca')}
          dica={naFila ? t('atracacao.dicaForaDaOrdem') : t('atracacao.dicaDaMudanca')}
          maxLength={100}
          value={motivo}
          onChange={(evento) => setMotivo(evento.target.value)}
        />
      )}
    </DialogoDeFormulario>
  )
}
