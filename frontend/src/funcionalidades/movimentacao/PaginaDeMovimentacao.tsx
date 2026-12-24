import { type ReactNode, useState } from 'react'
import type { Escala, EscalaNaFila, Evento, Painel } from '@/api/cliente'
import { usePodeOperar, usePorto } from '@/app/porto'
import { Botao } from '@/componentes/Botao'
import { Consulta, Vazio } from '@/componentes/Estados'
import { CARGAS, EVENTOS, momento, volume } from '@/componentes/formatos'
import { Pagina } from '@/componentes/Pagina'
import { Tabela } from '@/componentes/Tabela'
import { usePainel } from './consultas'
import { DialogoDeAtracacao } from './DialogoDeAtracacao'
import { DialogoDeEvento } from './DialogoDeEvento'
import { Diario } from './Diario'

export function PaginaDeMovimentacao() {
  const { porto } = usePorto()
  const painel = usePainel(porto.id)
  return (
    <Pagina
      titulo="Movimentação"
      descricao="Registre cada passo do navio na hora em que aconteceu, da chegada à saída."
    >
      <Consulta consulta={painel}>{(dados) => <Listas painel={dados} />}</Consulta>
    </Pagina>
  )
}

type Janela =
  | { tipo: 'atracar'; escala: EscalaNaFila }
  | { tipo: 'diario'; escala: Escala }
  | { tipo: 'registrar'; escala: Escala; evento: Exclude<Evento, 'ATRACACAO'> }

function Listas({ painel }: { painel: Painel }) {
  const { porto, esperadas, fila, bercos, sugestao } = painel
  const [janela, setJanela] = useState<Janela | null>(null)
  const atracadas = bercos.flatMap((berco) => berco.escala ?? [])
  const fechar = () => setJanela(null)

  const acoes = (escala: Escala) => (
    <Acoes
      escala={escala}
      aoRegistrar={(evento) => {
        const naFila = fila.find((e) => e.id === escala.id)
        if (evento !== 'ATRACACAO') setJanela({ tipo: 'registrar', escala, evento })
        else if (naFila) setJanela({ tipo: 'atracar', escala: naFila })
      }}
      aoAbrirDiario={() => setJanela({ tipo: 'diario', escala })}
    />
  )
  const navio = { nome: 'Navio', valor: (e: Escala) => e.navio.nome }
  const carga = {
    nome: 'Carga',
    valor: (e: Escala) => `${CARGAS[e.carga.tipo]}, ${volume(e.carga.volume, e.carga.tipo)}`,
  }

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
            { nome: 'Atracou', valor: (e) => e.atracacao && momento(e.atracacao.inicio) },
            { nome: 'Operação', valor: operacao },
          ]}
          acoes={acoes}
        />
      </Secao>
      <Secao titulo="Fundeados" total={fila.length} vazio="Nenhum navio espera berço.">
        <Tabela
          legenda="Navios fundeados"
          itens={fila}
          chave={(e) => e.id}
          colunas={[
            navio,
            carga,
            { nome: 'Chegou', valor: (e) => e.chegou_em && momento(e.chegou_em) },
          ]}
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

      {janela?.tipo === 'atracar' && (
        <DialogoDeAtracacao
          escala={fila.find((e) => e.id === janela.escala.id) ?? janela.escala}
          bercos={bercos}
          sugestao={sugestao}
          portoId={porto.id}
          aoFechar={fechar}
        />
      )}
      {janela?.tipo === 'registrar' && (
        <DialogoDeEvento {...janela} portoId={porto.id} aoFechar={fechar} />
      )}
      {janela?.tipo === 'diario' && (
        <Diario escala={janela.escala} portoId={porto.id} aoFechar={fechar} />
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
  aoRegistrar,
  aoAbrirDiario,
}: {
  escala: Escala
  aoRegistrar: (evento: Evento) => void
  aoAbrirDiario: () => void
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
            onClick={() => aoRegistrar(evento)}
          >
            {EVENTOS[evento].acao}
          </Botao>
        ))}
      <Botao
        variante="secundario"
        tamanho="pequeno"
        aria-label={`Diário: ${nome}`}
        onClick={aoAbrirDiario}
      >
        Diário
      </Botao>
    </>
  )
}

function operacao({ atracacao }: Escala): string {
  if (atracacao?.operacao_fim) return `Encerrada em ${momento(atracacao.operacao_fim)}`
  if (atracacao?.operacao_inicio) return `Desde ${momento(atracacao.operacao_inicio)}`
  return 'Não iniciada'
}
