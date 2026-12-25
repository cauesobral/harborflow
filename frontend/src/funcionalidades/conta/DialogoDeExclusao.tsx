import { t } from 'i18next'
import { useState } from 'react'
import { Trans } from 'react-i18next'
import type { Conta } from '@/api/cliente'
import { useAvisar } from '@/componentes/Avisos'
import { Campo } from '@/componentes/Campo'
import { Dialogo, RodapeDoFormulario } from '@/componentes/Dialogo'
import { useExcluirConta } from './consultas'

export function DialogoDeExclusao({ conta, aoFechar }: { conta: Conta; aoFechar: () => void }) {
  const excluir = useExcluirConta()
  const avisar = useAvisar()
  const [confirmacao, setConfirmacao] = useState('')

  return (
    <Dialogo titulo={t('conta.excluirMinha')} aoFechar={aoFechar}>
      <form
        className="grid gap-4"
        onSubmit={async (evento) => {
          evento.preventDefault()
          // A tela some junto com a sessão, então o aviso não pode depender dela
          await excluir.mutateAsync(confirmacao).then(
            () => avisar(t('conta.excluida')),
            () => {},
          )
        }}
      >
        <p>
          <Trans
            i18nKey="conta.exclusaoAviso"
            values={{ nome: conta.nome_usuario }}
            components={{ forte: <strong className="break-words" /> }}
          />
        </p>
        <p className="text-suave">{t('conta.exclusaoRegistros')}</p>
        <Campo
          rotulo={conta.tem_senha ? t('conta.senhaAtual') : t('conta.nomeDeUsuario')}
          type={conta.tem_senha ? 'password' : 'text'}
          autoComplete={conta.tem_senha ? 'current-password' : 'off'}
          autoCapitalize="none"
          dica={conta.tem_senha ? undefined : t('conta.digiteONome', { nome: conta.nome_usuario })}
          value={confirmacao}
          onChange={(evento) => setConfirmacao(evento.target.value)}
        />
        <RodapeDoFormulario
          acao={t('conta.excluirConta')}
          perigo
          ocupado={excluir.isPending}
          desabilitado={!confirmacao}
          erro={excluir.error?.message}
          aoFechar={aoFechar}
        />
      </form>
    </Dialogo>
  )
}
