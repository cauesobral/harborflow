import { t } from 'i18next'
import { useState } from 'react'
import { api, type Berco, ler } from '@/api/cliente'
import { useOperacao, usePorto } from '@/app/porto'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Confirmacao } from '@/componentes/Dialogo'
import { Consulta, Vazio } from '@/componentes/Estados'
import { comprimento, metros, nomeDaCarga } from '@/componentes/formatos'
import { Pagina } from '@/componentes/Pagina'
import { Tabela } from '@/componentes/Tabela'
import { usePainel } from '@/funcionalidades/movimentacao/consultas'
import { FormularioDeBerco } from './FormularioDeBerco'

type Janela = { tipo: 'criar' } | { tipo: 'editar' | 'excluir'; berco: Berco }

export function PaginaDeBercos() {
  const { porto } = usePorto()
  const avisar = useAvisar()
  const [janela, setJanela] = useState<Janela | null>(null)
  const painel = usePainel(porto.id)
  const excluir = useOperacao(porto.id, (bercoId: string) =>
    ler(
      api.DELETE('/api/v1/portos/{porto_id}/bercos/{berco_id}', {
        params: { path: { porto_id: porto.id, berco_id: bercoId } },
      }),
    ),
  )

  return (
    <Pagina
      titulo={t('menu.bercos')}
      descricao={t('bercos.descricao', { porto: porto.nome })}
      acao={<Botao onClick={() => setJanela({ tipo: 'criar' })}>{t('bercos.cadastrar')}</Botao>}
    >
      <Consulta consulta={painel}>
        {({ bercos }) =>
          bercos.length === 0 ? (
            <Vazio>{t('bercos.vazio')}</Vazio>
          ) : (
            <Tabela
              legenda={t('bercos.legenda')}
              itens={bercos}
              chave={(berco) => berco.id}
              nomeDoItem={(berco) => berco.identificador}
              colunas={[
                { nome: t('geral.berco'), valor: (b) => b.identificador },
                {
                  nome: t('bercos.naviosAte'),
                  valor: (b) => comprimento(b.comprimento_max_m ?? null),
                },
                {
                  nome: t('bercos.caladoAte'),
                  valor: (b) => (b.calado_max_m ? metros(b.calado_max_m) : t('bercos.oDoCanal')),
                },
                {
                  nome: t('bercos.cargas'),
                  valor: (b) =>
                    b.tipos_carga.map((tipo) => nomeDaCarga(tipo)).join(t('geral.virgula')),
                },
                { nome: t('geral.situacao'), valor: situacao, resumo: 'linha' },
              ]}
              acoes={(berco) => (
                <>
                  <Botao
                    variante="secundario"
                    tamanho="pequeno"
                    aria-label={t('geral.editarItem', { nome: berco.identificador })}
                    onClick={() => setJanela({ tipo: 'editar', berco })}
                  >
                    {t('geral.editar')}
                  </Botao>
                  <Botao
                    variante="secundario"
                    tamanho="pequeno"
                    aria-label={t('bercos.excluirBerco', { nome: berco.identificador })}
                    onClick={() => {
                      excluir.reset()
                      setJanela({ tipo: 'excluir', berco })
                    }}
                  >
                    {t('bercos.excluir')}
                  </Botao>
                </>
              )}
            />
          )
        }
      </Consulta>

      {(janela?.tipo === 'criar' || janela?.tipo === 'editar') && (
        <FormularioDeBerco
          berco={janela.tipo === 'editar' ? janela.berco : undefined}
          aoFechar={() => setJanela(null)}
        />
      )}
      {janela?.tipo === 'excluir' && (
        <Confirmacao
          titulo={t('bercos.excluirTitulo', { nome: janela.berco.identificador })}
          acao={t('bercos.excluirAcao')}
          perigo
          ocupado={excluir.isPending}
          erro={excluir.error?.message}
          aoFechar={() => setJanela(null)}
          aoConfirmar={() =>
            excluir.mutate(janela.berco.id, {
              onSuccess: () => {
                setJanela(null)
                avisar(t('bercos.excluido', { nome: janela.berco.identificador }))
              },
            })
          }
        >
          {t('bercos.excluirAviso')}
        </Confirmacao>
      )}
    </Pagina>
  )
}

function situacao({ escala, ocupado_por, em_manutencao }: Berco): string {
  if (ocupado_por && !escala) return t('bercos.ocupadoPor', { navio: ocupado_por })
  if (escala) return t('bercos.ocupadoPor', { navio: escala.navio.nome })
  return em_manutencao ? t('geral.emManutencao') : t('geral.livre')
}
