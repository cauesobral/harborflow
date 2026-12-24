import { type Acesso, api, ler } from '@/api/cliente'
import { momento } from '@/componentes/formatos'
import { ListaPaginada } from '@/componentes/Paginacao'
import { Tabela } from '@/componentes/Tabela'

const EVENTOS: Record<Acesso['evento'], string> = {
  LOGIN: 'Entrou',
  SAIDA: 'Saiu',
  FALHA: 'Falhou ao entrar',
}

export function Acessos() {
  return (
    <>
      <p className="mb-4 max-w-prose text-suave">
        Entradas, saídas e falhas dos últimos 90 dias, em todos os portos.
      </p>
      <ListaPaginada
        chave={['acessos']}
        buscar={(query) => ler(api.GET('/api/v1/acessos', { params: { query } }))}
        vazio="Nenhum acesso registrado."
      >
        {(acessos) => (
          <Tabela
            legenda="Histórico de acessos"
            itens={acessos}
            chave={(acesso) => acesso.id}
            colunas={[
              { nome: 'Usuário', valor: (a) => a.nome_usuario ?? 'Não identificado' },
              { nome: 'Evento', valor: (a) => EVENTOS[a.evento] },
              { nome: 'Quando', valor: (a) => momento(a.ocorrido_em) },
              { nome: 'Endereço IP', valor: (a) => a.ip ?? 'Não informado' },
            ]}
          />
        )}
      </ListaPaginada>
    </>
  )
}
