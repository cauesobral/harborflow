import { useState } from 'react'
import type { Conta } from '@/api/cliente'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Campo, MensagemDeErro } from '@/componentes/Campo'
import { Dialogo } from '@/componentes/Dialogo'
import { useExcluirConta } from './consultas'

export function DialogoDeExclusao({ conta, aoFechar }: { conta: Conta; aoFechar: () => void }) {
  const excluir = useExcluirConta()
  const avisar = useAvisar()
  const [confirmacao, setConfirmacao] = useState('')

  return (
    <Dialogo titulo="Excluir minha conta" aoFechar={aoFechar}>
      <form
        className="grid gap-4"
        onSubmit={async (evento) => {
          evento.preventDefault()
          // A tela some junto com a sessão, então o aviso não pode depender dela
          await excluir.mutateAsync(confirmacao).then(
            () => avisar('Sua conta foi excluída.'),
            () => {},
          )
        }}
      >
        <p>
          A conta <strong className="break-words">{conta.nome_usuario}</strong>, a imagem e os
          relatórios são apagados na hora. <strong>Não há como desfazer.</strong>
        </p>
        <p className="text-suave">
          Os registros de acesso somem em até 90 dias. O que você registrou na operação de um porto
          continua no histórico dele, sem o seu nome.
        </p>
        <Campo
          rotulo={conta.tem_senha ? 'Senha atual' : 'Nome de usuário'}
          type={conta.tem_senha ? 'password' : 'text'}
          autoComplete={conta.tem_senha ? 'current-password' : 'off'}
          autoCapitalize="none"
          dica={conta.tem_senha ? undefined : `Digite ${conta.nome_usuario} para confirmar.`}
          value={confirmacao}
          onChange={(evento) => setConfirmacao(evento.target.value)}
        />
        <MensagemDeErro>{excluir.error?.message}</MensagemDeErro>
        <div className="flex flex-wrap justify-end gap-3">
          <Botao variante="secundario" onClick={aoFechar}>
            Voltar
          </Botao>
          <Botao
            type="submit"
            variante="perigo"
            disabled={!confirmacao}
            ocupado={excluir.isPending}
          >
            Excluir conta
          </Botao>
        </div>
      </form>
    </Dialogo>
  )
}
