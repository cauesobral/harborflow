import { t } from 'i18next'
import type { Relatorio } from '@/api/cliente'
import { dia, quantidade } from '@/componentes/formatos'
import { estaPendente } from './consultas'

type Props = { relatorios: Relatorio[]; visitante: boolean }

export function ListaDeRelatorios({ relatorios, visitante }: Props) {
  if (relatorios.length === 0) {
    return <p className="text-suave">{t('relatorios.nenhum')}</p>
  }
  return (
    <>
      <ul>
        {relatorios.map((relatorio) => (
          <Item key={relatorio.id} relatorio={relatorio} />
        ))}
      </ul>
      <p className="mt-2 text-sm text-suave">
        {visitante ? t('relatorios.soVoce') : t('relatorios.porSeteDias')}
      </p>
    </>
  )
}

function Item({ relatorio }: { relatorio: Relatorio }) {
  const { id, porto_nome, de, ate, situacao, navios, motivo_da_falha } = relatorio
  const periodo = t('relatorios.periodo', { de: dia(de), ate: dia(ate) })
  return (
    <li className="border-linha border-t py-2.5">
      <strong className="block font-semibold">{porto_nome}</strong>
      <span className="block text-sm text-suave">{t('relatorios.chegadasDe', { periodo })}</span>
      {estaPendente(relatorio) &&
        (situacao === 'NA_FILA' ? t('relatorios.naFila') : t('relatorios.gerando'))}
      {situacao === 'FALHOU' && <span className="text-erro">{motivo_da_falha}</span>}
      {situacao === 'PRONTO' && (
        <a
          href={`/api/v1/relatorios/${id}/arquivo`}
          download
          className="inline-flex min-h-9 items-center font-semibold text-agua-funda underline"
        >
          {t('relatorios.baixar', { count: navios ?? 0, total: quantidade(navios ?? 0) })}
          <span className="sr-only">
            : {porto_nome}
            {t('geral.virgula')}
            {periodo}
          </span>
        </a>
      )}
    </li>
  )
}
