import { useQuery } from '@tanstack/react-query'
import { t } from 'i18next'
import { useState } from 'react'
import { api, ler, type Usuario } from '@/api/cliente'
import { usePortos } from '@/app/porto'
import { Botao } from '@/componentes/Botao'
import { Consulta } from '@/componentes/Estados'
import { momento } from '@/componentes/formatos'
import { Tabela } from '@/componentes/Tabela'
import { CHAVE_DOS_USUARIOS, FormularioDeUsuario, nomeDoPerfil } from './FormularioDeUsuario'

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
        <p className="max-w-prose text-suave">{t('usuarios.descricao')}</p>
        <Botao onClick={() => setJanela({})}>{t('usuario.criar')}</Botao>
      </div>
      <Consulta consulta={usuarios}>
        {(lista) => (
          <Tabela
            legenda={t('administracao.secoes.usuarios')}
            itens={lista}
            chave={(usuario) => usuario.id}
            colunas={[
              { nome: t('acessos.usuario'), valor: (u) => u.nome_usuario },
              { nome: t('conta.email'), valor: (u) => u.email ?? '—' },
              { nome: t('usuario.perfil'), valor: (u) => nomeDoPerfil(u.perfil) },
              {
                nome: t('geral.porto'),
                valor: (u) => portos.find((p) => p.id === u.porto_id)?.nome ?? t('geral.todos'),
              },
              {
                nome: t('geral.situacao'),
                valor: (u) => (u.ativo ? t('usuarios.ativo') : t('usuarios.desativado')),
              },
              { nome: t('usuarios.criadoEm'), valor: (u) => momento(u.criado_em) },
            ]}
            acoes={(usuario) => (
              <Botao
                variante="secundario"
                tamanho="pequeno"
                aria-label={t('geral.editarItem', { nome: usuario.nome_usuario })}
                onClick={() => setJanela({ usuario })}
              >
                {t('geral.editar')}
              </Botao>
            )}
          />
        )}
      </Consulta>
      {janela && <FormularioDeUsuario alvo={janela.usuario} aoFechar={() => setJanela(null)} />}
    </>
  )
}
