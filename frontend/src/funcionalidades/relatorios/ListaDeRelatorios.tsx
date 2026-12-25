import type { Relatorio } from '@/api/cliente'
import { dia } from '@/componentes/formatos'
import { estaPendente } from './consultas'

type Props = { relatorios: Relatorio[]; visitante: boolean }

export function ListaDeRelatorios({ relatorios, visitante }: Props) {
  if (relatorios.length === 0) {
    return <p className="text-suave">Nenhum relatório. Peça um na tela Histórico.</p>
  }
  return (
    <>
      <ul>
        {relatorios.map((relatorio) => (
          <Item key={relatorio.id} relatorio={relatorio} />
        ))}
      </ul>
      <p className="mt-2 text-sm text-suave">
        {visitante ? 'Só você os vê, até sair da demonstração.' : 'Ficam disponíveis por 7 dias.'}
      </p>
    </>
  )
}

function Item({ relatorio }: { relatorio: Relatorio }) {
  const { id, porto_nome, de, ate, situacao, navios, motivo_da_falha } = relatorio
  const periodo = `${dia(de)} a ${dia(ate)}`
  return (
    <li className="border-linha border-t py-2.5">
      <strong className="block font-semibold">{porto_nome}</strong>
      <span className="block text-sm text-suave">Chegadas de {periodo}</span>
      {estaPendente(relatorio) && (situacao === 'NA_FILA' ? 'Na fila…' : 'Gerando…')}
      {situacao === 'FALHOU' && <span className="text-erro">{motivo_da_falha}</span>}
      {situacao === 'PRONTO' && (
        <a
          href={`/api/v1/relatorios/${id}/arquivo`}
          download
          className="inline-flex min-h-9 items-center font-semibold text-agua-funda underline"
        >
          Baixar planilha ({navios === 1 ? '1 navio' : `${navios?.toLocaleString('pt-BR')} navios`})
          <span className="sr-only">
            : {porto_nome}, {periodo}
          </span>
        </a>
      )}
    </li>
  )
}
