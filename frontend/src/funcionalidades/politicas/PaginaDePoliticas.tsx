import { useQueryClient } from '@tanstack/react-query'
import { api, ler, type Politica } from '@/api/cliente'
import { useOperacao, usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Consulta, Vazio } from '@/componentes/Estados'
import { metros, POLITICAS } from '@/componentes/formatos'
import { Pagina } from '@/componentes/Pagina'
import { useFila } from '@/funcionalidades/escalas/consultas'

const PRIMEIROS = 10

export function PaginaDePoliticas() {
  return (
    <Pagina
      titulo="Políticas"
      descricao={`Compare como cada política ordena os ${PRIMEIROS} primeiros navios agora. Em vermelho, os que o vento ou a maré impedem de atracar.`}
    >
      <div className="grid gap-x-8 gap-y-10 md:grid-cols-2">
        {(Object.keys(POLITICAS) as Politica[]).map((politica) => (
          <Previa key={politica} politica={politica} />
        ))}
      </div>
    </Pagina>
  )
}

function Previa({ politica }: { politica: Politica }) {
  const { porto, usuario } = usePorto()
  const { nome, descricao } = POLITICAS[politica]
  const fila = useFila(porto.id, politica)
  const emUso = porto.politica_padrao === politica

  return (
    <section aria-labelledby={politica}>
      <h2 id={politica}>{nome}</h2>
      <p className="mt-1 mb-3 text-suave md:min-h-12">{descricao}</p>
      <div className="mb-3 flex min-h-11 items-center">
        {emUso ? (
          <strong className="border-laranja border-b-3 font-semibold">Em uso neste porto</strong>
        ) : (
          usuario.perfil === 'ADMINISTRADOR' && <BotaoDeUso politica={politica} />
        )}
      </div>
      <Consulta consulta={fila}>
        {(navios) =>
          navios.length === 0 ? (
            <Vazio>A fila está vazia.</Vazio>
          ) : (
            <ol>
              {navios.slice(0, PRIMEIROS).map((escala) => (
                <li
                  key={escala.id}
                  className={`flex justify-between gap-3 border-linha border-t py-2 ${escala.bloqueios.length > 0 ? 'text-erro' : ''}`}
                >
                  <span>
                    {escala.navio.nome}
                    {escala.bloqueios.length > 0 && <span className="sr-only"> (impedido)</span>}
                  </span>
                  <span>{metros(escala.calado_m)}</span>
                </li>
              ))}
            </ol>
          )
        }
      </Consulta>
    </section>
  )
}

function BotaoDeUso({ politica }: { politica: Politica }) {
  const { porto } = usePorto()
  const avisar = useAvisar()
  const consultas = useQueryClient()
  const { nome } = POLITICAS[politica]
  const usar = useOperacao(porto.id, () =>
    ler(
      api.PATCH('/api/v1/portos/{porto_id}/configuracao', {
        params: { path: { porto_id: porto.id } },
        body: { politica_padrao: politica },
      }),
    ),
  )
  return (
    <Botao
      variante="secundario"
      ocupado={usar.isPending}
      aria-label={`Usar esta política: ${nome}`}
      onClick={() =>
        usar.mutate(undefined, {
          onSuccess: () => {
            void consultas.invalidateQueries({ queryKey: ['portos'] })
            avisar(`${nome} agora é a política do ${porto.nome}.`)
          },
          onError: (erro) => avisar(erro.message),
        })
      }
    >
      Usar esta política
    </Botao>
  )
}
