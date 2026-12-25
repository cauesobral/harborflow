import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { t } from 'i18next'
import { type ReactNode, useState } from 'react'
import { Trans } from 'react-i18next'
import { Link } from 'react-router'
import {
  api,
  type Cobertura,
  type EscalaDoHistorico,
  ler,
  type OpcoesDoHistorico,
} from '@/api/cliente'
import { chaveDoPorto, usePorto } from '@/app/porto'
import { Botao } from '@/componentes/Botao'
import { Campo } from '@/componentes/Campo'
import { Consulta, Vazio } from '@/componentes/Estados'
import {
  comprimento,
  dia,
  duracao,
  metros,
  momentoOuNada,
  naoInformado,
  nomeDaCarga,
  nomeDaPolitica,
  quantidade,
  TIPOS_DE_CARGA,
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
  nomeDaSituacao,
  paraConsulta,
  SITUACOES,
  type SituacaoNoHistorico,
  useFiltros,
} from './filtros'

export function PaginaDeHistorico() {
  const { porto } = usePorto()
  const { filtros, filtrando, filtrar, limpar, pagina, irPara } = useFiltros()
  const [aberta, setAberta] = useState<EscalaDoHistorico | null>(null)
  const { data: opcoes } = useOpcoes(porto.id)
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
      titulo={t('menu.historico')}
      descricao={t('historico.descricao')}
      acao={<PedirRelatorio de={filtros.de} ate={filtros.ate} />}
    >
      <BarraDeFiltros
        opcoes={opcoes}
        filtros={filtros}
        aoFiltrar={filtrar}
        aoLimpar={filtrando ? limpar : undefined}
      />
      <Consulta consulta={historico}>
        {({ total, escalas }) => (
          <>
            <p role="status" className="mb-3 text-suave">
              {t('historico.total', { count: total, total: quantidade(total) })}
            </p>
            {opcoes && <AvisoDeCobertura cobertura={opcoes.cobertura} />}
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
  if (total > 0) return t('historico.fim')
  return filtrando ? t('historico.semResultado') : t('historico.vazio')
}

const opcoesDe = <T extends string>(valores: readonly T[], nomear: (valor: T) => string): Opcao[] =>
  valores.map((valor) => ({ valor, nome: nomear(valor) }))

const useOpcoes = (portoId: string) =>
  useQuery({
    queryKey: [...chaveDoPorto(portoId), 'opcoes-do-historico'],
    queryFn: () =>
      ler(
        api.GET('/api/v1/portos/{porto_id}/historico/opcoes', {
          params: { path: { porto_id: portoId } },
        }),
      ),
  })

/** Diz de que dias faltam navios, para que um período vazio não pareça um porto parado. */
function AvisoDeCobertura({ cobertura }: { cobertura: Cobertura }) {
  const { historico_de, historico_ate, acompanhado_desde } = cobertura
  if (!historico_de || !historico_ate) return null
  const periodo = { de: dia(historico_de), ate: dia(historico_ate) }

  return (
    <p className="mb-4 max-w-prose text-sm text-suave">
      {acompanhado_desde
        ? t('historico.coberturaDesde', { ...periodo, desde: dia(acompanhado_desde) })
        : t('historico.cobertura', periodo)}{' '}
      <Trans
        i18nKey="historico.lacuna"
        components={{
          fonte: (
            <Link
              className="underline"
              to="https://dados.transportes.gov.br/dataset/estadia-embarcacao"
              target="_blank"
              rel="noreferrer"
            />
          ),
        }}
      />
    </p>
  )
}

function BarraDeFiltros({
  opcoes,
  filtros,
  aoFiltrar,
  aoLimpar,
}: {
  opcoes: OpcoesDoHistorico | undefined
  filtros: Filtros
  aoFiltrar: (mudanca: Partial<Filtros>) => void
  aoLimpar?: () => void
}) {
  return (
    <search className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-6">
      <SelecaoMultipla
        rotulo={t('historico.status')}
        opcoes={opcoesDe(SITUACOES, nomeDaSituacao)}
        escolhidas={filtros.situacao}
        aoMudar={(situacao) => aoFiltrar({ situacao: situacao as Filtros['situacao'] })}
      />
      <SelecaoMultipla
        rotulo={t('geral.navio')}
        opcoes={(opcoes?.navios ?? []).map((nome) => ({ valor: nome, nome }))}
        escolhidas={filtros.navio}
        aoMudar={(navio) => aoFiltrar({ navio })}
      />
      <SelecaoMultipla
        rotulo={t('geral.carga')}
        opcoes={opcoesDe(TIPOS_DE_CARGA, nomeDaCarga)}
        escolhidas={filtros.carga}
        aoMudar={(carga) => aoFiltrar({ carga: carga as Filtros['carga'] })}
      />
      <SelecaoMultipla
        rotulo={t('geral.berco')}
        opcoes={(opcoes?.bercos ?? []).map((b) => ({ valor: b.id, nome: b.identificador }))}
        escolhidas={filtros.berco}
        aoMudar={(berco) => aoFiltrar({ berco })}
      />
      <Campo
        rotulo={t('historico.chegadaDe')}
        type="date"
        max={filtros.ate || undefined}
        value={filtros.de}
        onChange={(e) => aoFiltrar({ de: e.target.value })}
      />
      <Campo
        rotulo={t('historico.chegadaAte')}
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
          {t('historico.limpar')}
        </Botao>
      )}
    </search>
  )
}

function Grade({
  escalas,
  aoAbrir,
}: {
  escalas: EscalaDoHistorico[]
  aoAbrir: (escala: EscalaDoHistorico) => void
}) {
  return (
    <Tabela
      legenda={t('historico.legenda')}
      itens={escalas}
      chave={(escala) => escala.id}
      colunas={[
        {
          nome: t('geral.navio'),
          valor: ({ navio, calado_m }) => (
            <ComDetalhe
              detalhe={[
                navio.imo && `IMO ${navio.imo}`,
                navio.comprimento_m && comprimento(navio.comprimento_m),
                calado_m && t('historico.calado', { calado: metros(calado_m) }),
              ]
                .filter(Boolean)
                .join(', ')}
            >
              {navio.nome}
            </ComDetalhe>
          ),
        },
        {
          nome: t('historico.status'),
          valor: (e) => <Status situacao={e.situacao as SituacaoNoHistorico} />,
        },
        {
          nome: t('geral.carga'),
          valor: ({ carga, volume_estimado }) =>
            carga.tipo && carga.volume !== null ? (
              <ComDetalhe detalhe={volume(carga.volume, carga.tipo, volume_estimado)}>
                {nomeDaCarga(carga.tipo)}
              </ComDetalhe>
            ) : (
              naoInformado()
            ),
        },
        {
          nome: t('geral.berco'),
          valor: (e) =>
            bercos(e) && (
              <ComDetalhe
                detalhe={
                  e.atracacao?.politica
                    ? nomeDaPolitica(e.atracacao.politica)
                    : e.atracacao?.operador_id
                      ? t('historico.escolhaManual')
                      : e.do_historico
                        ? t('historico.dadosAbertos')
                        : t('historico.informadoPeloPorto')
                }
              >
                {bercos(e)}
              </ComDetalhe>
            ),
        },
        { nome: t('geral.chegou'), valor: (e) => momentoOuNada(e.chegou_em ?? null) },
        {
          nome: t('geral.atracou'),
          valor: atracou,
        },
        {
          nome: t('historico.saiu'),
          valor: (e) => e.situacao === 'CONCLUIDA' && momentoOuNada(e.atracacao?.fim ?? null),
        },
        { nome: t('historico.espera'), valor: (e) => tempo(e.tempos.espera_para_atracar_h) },
        { nome: t('historico.tempoAtracado'), valor: (e) => tempo(e.tempos.atracado_h) },
      ]}
      acoes={(e) => (
        <Botao
          variante="secundario"
          tamanho="pequeno"
          aria-label={t('geral.diarioDe', { nome: e.navio.nome })}
          onClick={() => aoAbrir(e)}
        >
          {t('geral.diario')}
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
      {nomeDaSituacao(situacao)}
    </span>
  )
}

/** Vazio enquanto a etapa não termina: a coluna já diz o que falta. */
const tempo = (horas: number | null) => horas !== null && duracao(horas)

/** Os berços por onde o navio passou, em ordem. */
function bercos({ atracacoes_anteriores, atracacao }: EscalaDoHistorico): string {
  return [...atracacoes_anteriores, ...(atracacao ? [atracacao] : [])]
    .map((passagem) => passagem.berco_identificador ?? naoInformado())
    .join(`${t('historico.depois')} `)
}
