import { t } from 'i18next'
import { type ReactNode, useState } from 'react'
import type { Escala, Painel } from '@/api/cliente'
import { usePodeOperar, usePorto } from '@/app/porto'
import { Botao } from '@/componentes/Botao'
import { Consulta, Vazio } from '@/componentes/Estados'
import {
  acaoDoEvento,
  momento,
  momentoOuNada,
  nomeDaCarga,
  nomeDoMotivo,
  volume,
} from '@/componentes/formatos'
import { Pagina } from '@/componentes/Pagina'
import { Tabela } from '@/componentes/Tabela'
import { useSemInformacao } from '@/funcionalidades/importacao/consultas'
import { EstadoDaImportacao } from '@/funcionalidades/importacao/EstadoDaImportacao'
import { atracou } from './atracou'
import { usePainel } from './consultas'
import { type Janela, JanelaDaEscala } from './JanelaDaEscala'

export function PaginaDeMovimentacao() {
  const { porto } = usePorto()
  const painel = usePainel(porto.id)
  return (
    <Pagina titulo={t('menu.movimentacao')} descricao={t('movimentacao.descricao')}>
      <EstadoDaImportacao porto={porto} />
      <Consulta consulta={painel}>{(dados) => <Listas painel={dados} />}</Consulta>
    </Pagina>
  )
}

function Listas({ painel }: { painel: Painel }) {
  const { esperadas, fila, bercos } = painel
  const [janela, setJanela] = useState<Janela | null>(null)
  const semInformacao = useSemInformacao(painel)
  const atracadas = bercos.flatMap((berco) => berco.escala ?? [])

  const acoes = (escala: Escala) => (
    <Acoes escala={escala} aoEscolher={(acao) => setJanela({ escala, acao })} />
  )
  const navio = { nome: t('geral.navio'), valor: (e: Escala) => e.navio.nome }
  const carga = {
    nome: t('geral.carga'),
    valor: (e: Escala) =>
      `${nomeDaCarga(e.carga.tipo)}, ${volume(e.carga.volume, e.carga.tipo, e.volume_estimado)}`,
  }

  // O aviso no alto da página já diz que não há leitura do porto
  if (semInformacao) return null

  return (
    <div className="grid gap-10">
      <Secao
        titulo={t('movimentacao.atracados')}
        total={atracadas.length}
        vazio={t('movimentacao.nenhumAtracado')}
      >
        <Tabela
          legenda={t('movimentacao.naviosAtracados')}
          itens={atracadas}
          chave={(e) => e.id}
          colunas={[
            navio,
            { nome: t('geral.berco'), valor: (e) => e.atracacao?.berco_identificador },
            carga,
            { nome: t('geral.atracou'), valor: atracou },
            {
              nome: t('movimentacao.operacao'),
              valor: (e) => <Operacao escala={e} clima={painel.clima} />,
            },
          ]}
          acoes={acoes}
        />
      </Secao>
      <Secao
        titulo={t('movimentacao.fundeados')}
        total={fila.length}
        vazio={t('movimentacao.nenhumFundeado')}
      >
        <Tabela
          legenda={t('movimentacao.naviosFundeados')}
          itens={fila}
          chave={(e) => e.id}
          colunas={[navio, carga, { nome: t('geral.chegou'), valor: chegada }]}
          acoes={acoes}
        />
      </Secao>
      <Secao
        titulo={t('movimentacao.esperados')}
        total={esperadas.length}
        vazio={t('movimentacao.nenhumEsperado')}
      >
        <Tabela
          legenda={t('movimentacao.naviosEsperados')}
          itens={esperadas}
          chave={(e) => e.id}
          colunas={[
            navio,
            carga,
            {
              nome: t('movimentacao.previsao'),
              valor: (e) => e.chegada_prevista && momento(e.chegada_prevista),
            },
          ]}
          acoes={acoes}
        />
      </Secao>

      {janela && (
        <JanelaDaEscala janela={janela} painel={painel} aoFechar={() => setJanela(null)} />
      )}
    </div>
  )
}

function Secao({
  titulo,
  total,
  vazio,
  children,
}: {
  titulo: string
  total: number
  vazio: string
  children: ReactNode
}) {
  return (
    <section aria-label={titulo}>
      <h2 className="mb-2">
        {titulo} ({total})
      </h2>
      {total > 0 ? children : <Vazio>{vazio}</Vazio>}
    </section>
  )
}

function Acoes({
  escala,
  aoEscolher,
}: {
  escala: Escala
  aoEscolher: (acao: Janela['acao']) => void
}) {
  const podeOperar = usePodeOperar()
  const { nome } = escala.navio
  return (
    <>
      {podeOperar &&
        escala.proximos_eventos.map((evento) => (
          <Botao
            key={evento}
            variante="secundario"
            tamanho="pequeno"
            aria-label={`${acaoDoEvento(evento)}: ${nome}`}
            onClick={() => aoEscolher(evento)}
          >
            {acaoDoEvento(evento)}
          </Botao>
        ))}
      <Botao
        variante="secundario"
        tamanho="pequeno"
        aria-label={t('geral.diarioDe', { nome })}
        onClick={() => aoEscolher('DIARIO')}
      >
        {t('geral.diario')}
      </Botao>
    </>
  )
}

function chegada({ chegou_em, na_fila_desde }: Escala): ReactNode {
  return (
    <>
      {momentoOuNada(chegou_em ?? null)}
      {na_fila_desde && (
        <span className="block text-sm text-suave">
          {t('movimentacao.perdeuAVez', { momento: momento(na_fila_desde) })}
        </span>
      )}
    </>
  )
}

function Operacao({ escala, clima }: { escala: Escala; clima: Painel['clima'] }) {
  const { atracacao, produtividade, carga } = escala
  if (atracacao?.operacao_fim)
    return t('movimentacao.encerrada', { momento: momento(atracacao.operacao_fim) })
  if (!atracacao?.operacao_inicio) {
    // O porto diz quem está atracado, mas não se já começou a operar
    return atracacao?.operador_id ? t('movimentacao.naoIniciada') : t('geral.naoInformada')
  }
  const parada = atracacao.paradas.find((p) => !p.fim)
  const alertas = [
    !parada && clima?.cargas_paradas.includes(carga.tipo) && t('movimentacao.chove'),
    produtividade?.abaixo_da_minima && t('movimentacao.abaixoDaMinima'),
  ].filter(Boolean)
  return (
    <>
      {parada
        ? t('movimentacao.paradaDesde', {
            momento: momento(parada.inicio),
            motivo: nomeDoMotivo(parada.motivo).toLowerCase(),
          })
        : t('movimentacao.desde', { momento: momento(atracacao.operacao_inicio) })}
      {produtividade?.prazo && !produtividade.abaixo_da_minima && (
        <span className="block text-sm text-suave">
          {t('movimentacao.terminarAte', { momento: momento(produtividade.prazo) })}
        </span>
      )}
      {alertas.map((alerta) => (
        <strong key={String(alerta)} className="block font-semibold text-erro text-sm">
          {alerta}
        </strong>
      ))}
    </>
  )
}
