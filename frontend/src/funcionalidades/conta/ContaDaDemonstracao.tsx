import { t } from 'i18next'
import { Link } from 'react-router'
import { estiloDeBotao } from '@/componentes/Botao'
import { useOpcoesDeAcesso } from '@/funcionalidades/sessao/sessao'

/** No lugar das opções da conta, para o visitante. */
export function ContaDaDemonstracao() {
  const { data: opcoes } = useOpcoesDeAcesso()
  return (
    <>
      <p>
        {t('conta.demonstracao')}
        {opcoes?.cadastro && ` ${t('conta.demonstracaoCadastro')}`}
      </p>
      {opcoes?.cadastro && (
        <Link to="/cadastro" className={`mt-4 ${estiloDeBotao()}`}>
          {t('conta.criarMinha')}
        </Link>
      )}
    </>
  )
}
