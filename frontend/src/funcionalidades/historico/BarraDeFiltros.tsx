import { t } from 'i18next'
import type { OpcoesDoHistorico } from '@/api/cliente'
import { Botao } from '@/componentes/Botao'
import { Campo } from '@/componentes/Campo'
import { nomeDaCarga, TIPOS_DE_CARGA } from '@/componentes/formatos'
import { type Opcao, SelecaoMultipla } from '@/componentes/SelecaoMultipla'
import { type Filtros, invertido, nomeDaSituacao, SITUACOES } from './filtros'

export function BarraDeFiltros({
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
        erro={invertido(filtros) ? t('historico.antesDoInicio') : undefined}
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

const opcoesDe = <T extends string>(valores: readonly T[], nomear: (valor: T) => string): Opcao[] =>
  valores.map((valor) => ({ valor, nome: nomear(valor) }))
