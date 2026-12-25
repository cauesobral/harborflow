import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { type ReactNode, useState } from 'react'
import { api, type Escala, ler } from '@/api/cliente'
import { chaveDoPorto, usePorto } from '@/app/porto'
import { Botao } from '@/componentes/Botao'
import { Campo } from '@/componentes/Campo'
import { Consulta, Vazio } from '@/componentes/Estados'
import {
  CARGAS,
  comprimento,
  duracao,
  metros,
  momentoOuNada,
  POLITICAS,
  volume,
} from '@/componentes/formatos'
import { Pagina } from '@/componentes/Pagina'
import { Paginas, POR_PAGINA } from '@/componentes/Paginacao'
import { type Opcao, SelecaoMultipla } from '@/componentes/SelecaoMultipla'
import { Tabela } from '@/componentes/Tabela'
import { atracou } from '@/funcionalidades/movimentacao/atracou'
import { Diario } from '@/funcionalidades/movimentacao/Diario'
import { PedirRelatorio } from '@/funcionalidades/relatorios/PedirRelatorio'
import {
  type Filtros,
  paraConsulta,
  SITUACOES,
  type SituacaoNoHistorico,
  useFiltros,
} from './filtros'

export function PaginaDeHistorico() {
  const { porto } = usePorto()
  const { filtros, filtrando, filtrar, limpar, pagina, irPara } = useFiltros()
  const [aberta, setAberta] = useState<Escala | null>(null)
  const query = { ...paraConsulta(filtros), pagina, limite: POR_PAGINA }
  const historico = useQuery({
    queryKey: [...chaveDoPorto(porto.id), 'historico', query],
    queryFn: () =>
      ler(
        api.GET('/api/v1/portos/{porto_id}/historico', {
          params: { path: { porto_id: porto.id }, query },
        }),
      ),
    placeholderData: keepPreviousData,
  })
  return (
    <Pagina
      titulo="Histórico"
      descricao="Todos os navios que já chegaram ao porto, da chegada mais recente à mais antiga. Sem um período, inclui aqueles cuja chegada o porto não informou."
      acao={<PedirRelatorio de={filtros.de} ate={filtros.ate} />}
    >
      <BarraDeFiltros
        portoId={porto.id}
        filtros={filtros}
        aoFiltrar={filtrar}
        aoLimpar={filtrando ? limpar : undefined}
      />
      <Consulta consulta={historico}>
        {({ total, escalas }) => (
          <>
            <p role="status" className="mb-3 text-suave">
              {total === 1 ? '1 navio' : `${total.toLocaleString('pt-BR')} navios`}
            </p>
            {escalas.length > 0 ? (
              <Grade escalas={escalas} aoAbrir={setAberta} />
            ) : (
              <Vazio>{mensagemVazia(total, filtrando)}</Vazio>
            )}
            <Paginas
              pagina={pagina}
              haProxima={pagina * POR_PAGINA < total}
              carregando={historico.isPlaceholderData}
              aoMudar={irPara}
            />
          </>
        )}
      </Consulta>
      {aberta && (
        <Diario
          escala={historico.data?.escalas.find(({ id }) => id === aberta.id) ?? aberta}
          portoId={porto.id}
          aoFechar={() => setAberta(null)}
        />
      )}
    </Pagina>
  )
}

function mensagemVazia(total: number, filtrando: boolean): string {
  if (total > 0) return 'Não há mais navios nesta página.'
  return filtrando
    ? 'Nenhum navio atende a estes filtros.'
    : 'Nenhum navio chegou ainda. Eles aparecem aqui depois da chegada.'
}

const opcoesDe = <T extends string>(nomes: Record<T, string>): Opcao[] =>
  Object.entries<string>(nomes).map(([valor, nome]) => ({ valor, nome }))

function BarraDeFiltros({
  portoId,
  filtros,
  aoFiltrar,
  aoLimpar,
}: {
  portoId: string
  filtros: Filtros
  aoFiltrar: (mudanca: Partial<Filtros>) => void
  aoLimpar?: () => void
}) {
  const { data: opcoes } = useQuery({
    queryKey: [...chaveDoPorto(portoId), 'opcoes-do-historico'],
    queryFn: () =>
      ler(
        api.GET('/api/v1/portos/{porto_id}/historico/opcoes', {
          params: { path: { porto_id: portoId } },
        }),
      ),
  })
  return (
    <search className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-6">
      <SelecaoMultipla
        rotulo="Status"
        opcoes={opcoesDe(SITUACOES)}
        escolhidas={filtros.situacao}
        aoMudar={(situacao) => aoFiltrar({ situacao: situacao as Filtros['situacao'] })}
      />
      <SelecaoMultipla
        rotulo="Navio"
        opcoes={(opcoes?.navios ?? []).map((nome) => ({ valor: nome, nome }))}
        escolhidas={filtros.navio}
        aoMudar={(navio) => aoFiltrar({ navio })}
      />
      <SelecaoMultipla
        rotulo="Carga"
        opcoes={opcoesDe(CARGAS)}
        escolhidas={filtros.carga}
        aoMudar={(carga) => aoFiltrar({ carga: carga as Filtros['carga'] })}
      />
      <SelecaoMultipla
        rotulo="Berço"
        opcoes={(opcoes?.bercos ?? []).map((b) => ({ valor: b.id, nome: b.identificador }))}
        escolhidas={filtros.berco}
        aoMudar={(berco) => aoFiltrar({ berco })}
      />
      <Campo
        rotulo="Chegada de"
        type="date"
        max={filtros.ate || undefined}
        value={filtros.de}
        onChange={(e) => aoFiltrar({ de: e.target.value })}
      />
      <Campo
        rotulo="Chegada até"
        type="date"
        min={filtros.de || undefined}
        value={filtros.ate}
        onChange={(e) => aoFiltrar({ ate: e.target.value })}
      />
      {aoLimpar && (
        <Botao
          variante="secundario"
          tamanho="pequeno"
          className="justify-self-start"
          onClick={aoLimpar}
        >
          Limpar filtros
        </Botao>
      )}
    </search>
  )
}

function Grade({ escalas, aoAbrir }: { escalas: Escala[]; aoAbrir: (escala: Escala) => void }) {
  return (
    <Tabela
      legenda="Navios que já chegaram ao porto"
      itens={escalas}
      chave={(escala) => escala.id}
      colunas={[
        {
          nome: 'Navio',
          valor: ({ navio, calado_m }) => (
            <ComDetalhe
              detalhe={[
                navio.imo && `IMO ${navio.imo}`,
                navio.comprimento_m && comprimento(navio.comprimento_m),
                calado_m && `calado ${metros(calado_m)}`,
              ]
                .filter(Boolean)
                .join(', ')}
            >
              {navio.nome}
            </ComDetalhe>
          ),
        },
        { nome: 'Status', valor: (e) => <Status situacao={e.situacao as SituacaoNoHistorico} /> },
        {
          nome: 'Carga',
          valor: ({ carga, volume_estimado }) => (
            <ComDetalhe detalhe={volume(carga.volume, carga.tipo, volume_estimado)}>
              {CARGAS[carga.tipo]}
            </ComDetalhe>
          ),
        },
        {
          nome: 'Berço',
          valor: (e) =>
            e.atracacao && (
              <ComDetalhe
                detalhe={
                  e.atracacao.politica
                    ? POLITICAS[e.atracacao.politica].nome
                    : e.atracacao.operador_id
                      ? 'Escolha manual'
                      : 'Informado pelo porto'
                }
              >
                {bercos(e)}
              </ComDetalhe>
            ),
        },
        { nome: 'Chegou', valor: (e) => momentoOuNada(e.chegou_em ?? null) },
        {
          nome: 'Atracou',
          valor: atracou,
        },
        {
          nome: 'Saiu',
          valor: (e) => e.situacao === 'CONCLUIDA' && momentoOuNada(e.atracacao?.fim ?? null),
        },
        { nome: 'Espera', valor: (e) => tempo(e.tempos.espera_para_atracar_h) },
        { nome: 'Atracado', valor: (e) => tempo(e.tempos.atracado_h) },
      ]}
      acoes={(e) => (
        <Botao
          variante="secundario"
          tamanho="pequeno"
          aria-label={`Diário: ${e.navio.nome}`}
          onClick={() => aoAbrir(e)}
        >
          Diário
        </Botao>
      )}
    />
  )
}

function ComDetalhe({ detalhe, children }: { detalhe: string; children: ReactNode }) {
  return (
    <>
      {children}
      <span className="block font-normal text-sm text-suave">{detalhe}</span>
    </>
  )
}

const CORES: Record<SituacaoNoHistorico, string> = {
  NA_FILA: 'bg-creme ring-1 ring-inset ring-leito',
  ATRACADA: 'bg-agua',
  CONCLUIDA: 'ring-1 ring-inset ring-suave',
  CANCELADA: 'text-erro ring-1 ring-inset ring-erro',
}

function Status({ situacao }: { situacao: SituacaoNoHistorico }) {
  return (
    <span
      className={`inline-block whitespace-nowrap rounded-full px-2.5 py-0.5 font-medium text-sm ${CORES[situacao]}`}
    >
      {SITUACOES[situacao]}
    </span>
  )
}

/** Vazio enquanto a etapa não termina: a coluna já diz o que falta. */
const tempo = (horas: number | null) => horas !== null && duracao(horas)

/** Os berços por onde o navio passou, em ordem. */
function bercos({ atracacoes_anteriores, atracacao }: Escala): string {
  return [...atracacoes_anteriores, ...(atracacao ? [atracacao] : [])]
    .map((passagem) => passagem.berco_identificador)
    .join(', depois ')
}
