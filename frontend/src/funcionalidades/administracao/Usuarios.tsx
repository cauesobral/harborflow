import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api, ler, type Usuario } from '@/api/cliente'
import { usePortos } from '@/app/porto'
import { Botao } from '@/componentes/Botao'
import { Consulta } from '@/componentes/Estados'
import { momento } from '@/componentes/formatos'
import { Tabela } from '@/componentes/Tabela'
import { CHAVE_DOS_USUARIOS, FormularioDeUsuario, PERFIS } from './FormularioDeUsuario'

export function Usuarios() {
  const usuarios = useQuery({
    queryKey: CHAVE_DOS_USUARIOS,
    queryFn: () => ler(api.GET('/api/v1/usuarios')),
  })
  const { data: portos = [] } = usePortos()
  const [janela, setJanela] = useState<{ usuario?: Usuario } | null>(null)

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-prose text-suave">
          Quem se cadastra pelo site só consulta, até você trocar o perfil para operador e escolher
          o porto. O administrador acessa todos os portos e gerencia os cadastros.
        </p>
        <Botao onClick={() => setJanela({})}>Criar usuário</Botao>
      </div>
      <Consulta consulta={usuarios}>
        {(lista) => (
          <Tabela
            legenda="Usuários"
            itens={lista}
            chave={(usuario) => usuario.id}
            colunas={[
              { nome: 'Usuário', valor: (u) => u.nome_usuario },
              { nome: 'E-mail', valor: (u) => u.email ?? '—' },
              { nome: 'Perfil', valor: (u) => PERFIS[u.perfil] },
              {
                nome: 'Porto',
                valor: (u) => portos.find((p) => p.id === u.porto_id)?.nome ?? 'Todos',
              },
              { nome: 'Situação', valor: (u) => (u.ativo ? 'Ativo' : 'Desativado') },
              { nome: 'Criado em', valor: (u) => momento(u.criado_em) },
            ]}
            acoes={(usuario) => (
              <Botao
                variante="secundario"
                tamanho="pequeno"
                aria-label={`Editar ${usuario.nome_usuario}`}
                onClick={() => setJanela({ usuario })}
              >
                Editar
              </Botao>
            )}
          />
        )}
      </Consulta>
      {janela && <FormularioDeUsuario alvo={janela.usuario} aoFechar={() => setJanela(null)} />}
    </>
  )
}
