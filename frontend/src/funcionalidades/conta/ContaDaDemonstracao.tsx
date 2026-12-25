import { Link } from 'react-router'
import { estiloDeBotao } from '@/componentes/Botao'
import { useOpcoesDeAcesso } from '@/funcionalidades/sessao/sessao'

/** No lugar das opções da conta, para o visitante. */
export function ContaDaDemonstracao() {
  const { data: opcoes } = useOpcoesDeAcesso()
  return (
    <>
      <p>
        Todos os visitantes usam esta mesma conta, por isso ela não pode ser alterada nem excluída.
        {opcoes?.cadastro && ' Com uma conta só sua, você pode mudar a imagem, os dados e a senha.'}
      </p>
      {opcoes?.cadastro && (
        <Link to="/cadastro" className={`mt-4 ${estiloDeBotao()}`}>
          Criar minha conta
        </Link>
      )}
    </>
  )
}
