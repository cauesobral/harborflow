import { t } from 'i18next'
import { useState } from 'react'
import { Trans } from 'react-i18next'
import { Link } from 'react-router'
import type { Cobertura, EscalaDoHistorico } from '@/api/cliente'
import { usePorto } from '@/app/porto'
import { Consulta, Vazio } from '@/componentes/Estados'
import { dia, quantidade } from '@/componentes/formatos'
import { Pagina } from '@/componentes/Pagina'
import { Paginas, POR_PAGINA } from '@/componentes/Paginacao'
import { Diario } from '@/funcionalidades/movimentacao/Diario'
import { PedirRelatorio } from '@/funcionalidades/relatorios/PedirRelatorio'
import { BarraDeFiltros } from './BarraDeFiltros'
import { useHistorico, useOpcoesDoHistorico } from './consultas'
import { invertido, useFiltros } from './filtros'
import { Grade } from './Grade'

export function PaginaDeHistorico() {
  const { porto } = usePorto()
  const { filtros, filtrando, filtrar, limpar, pagina, irPara } = useFiltros()
  const [aberta, setAberta] = useState<EscalaDoHistorico | null>(null)
  const { data: opcoes } = useOpcoesDoHistorico(porto.id)
  const historico = useHistorico(porto.id, filtros, pagina)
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
      {invertido(filtros) ? (
        <Vazio>{t('historico.periodoInvalido')}</Vazio>
      ) : (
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
      )}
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
      />{' '}
      {t('historico.semChegada')}
    </p>
  )
}
