import { t } from 'i18next'
import type { Politica } from '@/api/cliente'
import { useConfigurarPorto, usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Consulta, Vazio } from '@/componentes/Estados'
import { metros, nomeDaPolitica, POLITICAS } from '@/componentes/formatos'
import { Pagina } from '@/componentes/Pagina'
import { useFila } from '@/funcionalidades/escalas/consultas'

const PRIMEIROS = 10

export function PaginaDePoliticas() {
  return (
    <Pagina titulo={t('menu.politicas')} descricao={t('politicas.descricao', { total: PRIMEIROS })}>
      <div className="grid gap-x-8 gap-y-10 md:grid-cols-2">
        {POLITICAS.map((politica) => (
          <Previa key={politica} politica={politica} />
        ))}
      </div>
    </Pagina>
  )
}

function Previa({ politica }: { politica: Politica }) {
  const { porto, usuario } = usePorto()

  const fila = useFila(porto.id, politica)
  const emUso = porto.politica_padrao === politica

  return (
    <section aria-labelledby={politica}>
      <h2 id={politica}>{nomeDaPolitica(politica)}</h2>
      <p className="mt-1 mb-3 text-suave md:min-h-12">{t(`politicas.${politica}.descricao`)}</p>
      <div className="mb-3 flex min-h-11 items-center">
        {emUso ? (
          <strong className="border-laranja border-b-3 font-semibold">
            {t('politicas.emUso')}
          </strong>
        ) : (
          usuario.perfil === 'ADMINISTRADOR' && <BotaoDeUso politica={politica} />
        )}
      </div>
      <Consulta consulta={fila}>
        {(navios) =>
          navios.length === 0 ? (
            <Vazio>{t('geral.filaVazia')}</Vazio>
          ) : (
            <ol>
              {navios.slice(0, PRIMEIROS).map((escala) => (
                <li
                  key={escala.id}
                  className={`flex justify-between gap-3 border-linha border-t py-2 ${escala.bloqueios.length > 0 ? 'text-erro' : ''}`}
                >
                  <span>
                    {escala.navio.nome}
                    {escala.bloqueios.length > 0 && (
                      <span className="sr-only"> {t('politicas.impedido')}</span>
                    )}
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
  const nome = nomeDaPolitica(politica)
  const usar = useConfigurarPorto(porto.id)
  return (
    <Botao
      variante="secundario"
      ocupado={usar.isPending}
      aria-label={t('politicas.usarNome', { nome })}
      onClick={() =>
        usar.mutate(
          { politica_padrao: politica },
          {
            onSuccess: () => avisar(t('politicas.trocada', { nome, porto: porto.nome })),
            onError: (erro) => avisar(erro.message),
          },
        )
      }
    >
      {t('politicas.usar')}
    </Botao>
  )
}
