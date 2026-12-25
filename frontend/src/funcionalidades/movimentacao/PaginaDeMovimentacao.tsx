import { type ReactNode, useState } from 'react'
import type { Escala, Painel } from '@/api/cliente'
import { usePodeOperar, usePorto } from '@/app/porto'
import { Botao } from '@/componentes/Botao'
import { Consulta, Vazio } from '@/componentes/Estados'
import {
  CARGAS,
  EVENTOS,
  MOTIVOS_DE_PARADA,
  momento,
  momentoOuNada,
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
    <Pagina
      titulo="Movimentação"
      descricao="Registre cada passo do navio na hora em que aconteceu, da chegada à saída."
    >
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
  const navio = { nome: 'Navio', valor: (e: Escala) => e.navio.nome }
  const carga = {
    nome: 'Carga',
    valor: (e: Escala) =>
      `${CARGAS[e.carga.tipo]}, ${volume(e.carga.volume, e.carga.tipo, e.volume_estimado)}`,
  }

  // O aviso no alto da página já diz que não há leitura do porto
  if (semInformacao) return null

  return (
    <div className="grid gap-10">
      <Secao titulo="Atracados" total={atracadas.length} vazio="Nenhum navio atracado.">
        <Tabela
          legenda="Navios atracados"
          itens={atracadas}
          chave={(e) => e.id}
          colunas={[
            navio,
            { nome: 'Berço', valor: (e) => e.atracacao?.berco_identificador },
            carga,
            { nome: 'Atracou', valor: atracou },
            { nome: 'Operação', valor: (e) => <Operacao escala={e} clima={painel.clima} /> },
          ]}
          acoes={acoes}
        />
      </Secao>
      <Secao titulo="Fundeados" total={fila.length} vazio="Nenhum navio espera berço.">
        <Tabela
          legenda="Navios fundeados"
          itens={fila}
          chave={(e) => e.id}
          colunas={[navio, carga, { nome: 'Chegou', valor: chegada }]}
          acoes={acoes}
        />
      </Secao>
      <Secao
        titulo="Esperados"
        total={esperadas.length}
        vazio="Nenhum navio anunciado. Inclua os próximos em Navios."
      >
        <Tabela
          legenda="Navios esperados"
          itens={esperadas}
          chave={(e) => e.id}
          colunas={[
            navio,
            carga,
            {
              nome: 'Previsão',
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
            aria-label={`${EVENTOS[evento].acao}: ${nome}`}
            onClick={() => aoEscolher(evento)}
          >
            {EVENTOS[evento].acao}
          </Botao>
        ))}
      <Botao
        variante="secundario"
        tamanho="pequeno"
        aria-label={`Diário: ${nome}`}
        onClick={() => aoEscolher('DIARIO')}
      >
        Diário
      </Botao>
    </>
  )
}

function chegada({ chegou_em, na_fila_desde }: Escala): ReactNode {
  return (
    <>
      {momentoOuNada(chegou_em ?? null)}
      {na_fila_desde && (
        <span className="block text-sm text-suave">Perdeu a vez em {momento(na_fila_desde)}</span>
      )}
    </>
  )
}

function Operacao({ escala, clima }: { escala: Escala; clima: Painel['clima'] }) {
  const { atracacao, produtividade, carga } = escala
  if (atracacao?.operacao_fim) return `Encerrada em ${momento(atracacao.operacao_fim)}`
  if (!atracacao?.operacao_inicio) {
    // O porto diz quem está atracado, mas não se já começou a operar
    return atracacao?.operador_id ? 'Não iniciada' : 'Não informada'
  }
  const parada = atracacao.paradas.find((p) => !p.fim)
  const alertas = [
    !parada && clima?.cargas_paradas.includes(carga.tipo) && 'Chove: pare a operação',
    produtividade?.abaixo_da_minima && 'Abaixo da produtividade mínima',
  ].filter(Boolean)
  return (
    <>
      {parada
        ? `Parada desde ${momento(parada.inicio)}: ${MOTIVOS_DE_PARADA[parada.motivo].toLowerCase()}`
        : `Desde ${momento(atracacao.operacao_inicio)}`}
      {produtividade?.prazo && !produtividade.abaixo_da_minima && (
        <span className="block text-sm text-suave">
          Terminar até {momento(produtividade.prazo)}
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
