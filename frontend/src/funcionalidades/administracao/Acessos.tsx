import { t } from 'i18next'
import { api, ler } from '@/api/cliente'
import { momento } from '@/componentes/formatos'
import { ListaPaginada } from '@/componentes/Paginacao'
import { Tabela } from '@/componentes/Tabela'

export function Acessos() {
  return (
    <>
      <p className="mb-4 max-w-prose text-suave">{t('acessos.descricao')}</p>
      <ListaPaginada
        chave={['acessos']}
        buscar={(query) => ler(api.GET('/api/v1/acessos', { params: { query } }))}
        vazio={t('acessos.vazio')}
      >
        {(acessos) => (
          <Tabela
            legenda={t('acessos.legenda')}
            itens={acessos}
            chave={(acesso) => acesso.id}
            colunas={[
              {
                nome: t('acessos.usuario'),
                valor: (a) => a.nome_usuario ?? t('acessos.naoIdentificado'),
              },
              { nome: t('acessos.evento'), valor: (a) => t(`acessos.eventos.${a.evento}`) },
              { nome: t('acessos.quando'), valor: (a) => momento(a.ocorrido_em) },
              { nome: t('acessos.ip'), valor: (a) => a.ip ?? t('geral.naoInformado') },
            ]}
          />
        )}
      </ListaPaginada>
    </>
  )
}
