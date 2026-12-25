import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { useTitulo } from '@/componentes/useTitulo'

const ESTILO_DO_LINK = 'font-medium underline underline-offset-4 hover:text-laranja'
const CONTATO = 'harborflow.official@gmail.com'

/** Aberta a todos. Mudou o que a API guarda ou por quanto tempo, mude também aqui. */
export function PaginaDePrivacidade() {
  useTitulo('Política de Privacidade')
  return (
    <main className="mx-auto grid max-w-3xl gap-8 px-5 pt-6 pb-16 leading-relaxed">
      <header>
        <Link to="/" className="inline-block">
          <img src="/logo.svg" alt="HarborFlow, ir ao início" className="h-16" />
        </Link>
        <h1 className="mt-6">Política de Privacidade</h1>
        <p className="mt-2 text-suave">Atualizada em 25 de dezembro de 2026.</p>
      </header>

      <p>
        O HarborFlow ajuda o operador portuário a decidir qual navio atracar, em qual berço e
        quando. É um projeto de portfólio, gratuito e sem anúncios. Esta página diz quais dados seus
        ele guarda, para quê e por quanto tempo.
      </p>

      <Secao titulo="O que guardamos">
        <Lista>
          <li>
            <strong>Conta:</strong> nome de usuário, e-mail, perfil, porto e data de criação. A
            senha nunca é guardada, só um código (hash) que permite conferi-la. Ficam até a conta
            ser excluída.
          </li>
          <li>
            <strong>Imagem da conta:</strong> só se você enviar uma. O site a reduz antes de enviar,
            o que também descarta dados escondidos nela, como o local da foto. Só você a vê. Fica
            até você removê-la ou excluir a conta.
          </li>
          <li>
            <strong>Acessos:</strong> data, endereço IP e navegador de cada entrada, saída e
            tentativa de entrar, para proteger as contas. São apagados após 90 dias.
          </li>
          <li>
            <strong>Troca de senha:</strong> o pedido e o e-mail da conta. São apagados cerca de 1
            hora depois.
          </li>
          <li>
            <strong>Relatórios:</strong> as planilhas que você pede. São apagadas após 7 dias.
          </li>
          <li>
            <strong>Operação do porto:</strong> cada registro feito por um operador leva o código
            interno da conta dele e continua no histórico.
          </li>
        </Lista>
        <p>
          Quem usa <strong>Ver demonstração</strong> não informa dados pessoais, e o HarborFlow não
          grava o IP nem o navegador da visita.
        </p>
      </Secao>

      <Secao titulo="Entrar com o Google">
        <p>
          O Google nos envia o identificador da sua conta, nome, e-mail e foto. Guardamos só o
          identificador, para reconhecer você nas próximas vezes, e o e-mail. O nome de usuário é
          criado a partir do e-mail. O nome e a foto são descartados.
        </p>
        <p>
          Não recebemos sua senha do Google nem acessamos seus e-mails, arquivos ou contatos. Esses
          dados servem só para você entrar no HarborFlow. Você pode desfazer a ligação em{' '}
          <a href="https://myaccount.google.com/connections" className={ESTILO_DO_LINK}>
            Conexões da sua conta do Google
          </a>
          . Isso não exclui a conta do HarborFlow.
        </p>
      </Secao>

      <Secao titulo="Quem recebe os dados">
        <p>
          Não vendemos dados nem os usamos para publicidade. Os administradores do HarborFlow veem
          as contas e os acessos. Estes serviços processam dados para o site funcionar:
        </p>
        <Lista>
          <li>
            <strong>Vercel:</strong> hospeda o site e recebe os dados técnicos de cada visita, como
            o endereço IP.
          </li>
          <li>
            <strong>MongoDB Atlas:</strong> hospeda o banco de dados, em São Paulo.
          </li>
          <li>
            <strong>Google:</strong> confere se você não é um robô (reCAPTCHA), o que inclui seu
            endereço IP, permite entrar com a conta do Google e entrega os e-mails de troca de
            senha. Vale também a{' '}
            <a href="https://policies.google.com/privacy?hl=pt-BR" className={ESTILO_DO_LINK}>
              Política de Privacidade do Google
            </a>
            .
          </li>
          <li>
            <strong>CloudAMQP:</strong> organiza a fila de relatórios. Recebe só o código do pedido.
          </li>
        </Lista>
      </Secao>

      <Secao titulo="Cookies">
        <p>
          O HarborFlow usa um só cookie, que mantém você conectado por até 8 horas. O reCAPTCHA e o
          botão do Google podem usar cookies próprios nas telas de entrada e de cadastro.
        </p>
        <p>
          Os alertas do sino que você já viu ficam anotados só no seu navegador. Essa lista não é
          enviada ao HarborFlow.
        </p>
      </Secao>

      <Secao titulo="Ver, corrigir ou excluir seus dados">
        <p>
          Clique no seu nome, no alto do site. Em <strong>Configurações</strong>, você vê e corrige
          seus dados. Em <strong>Excluir minha conta</strong>, apaga a conta na hora, com a imagem,
          os relatórios e os pedidos de troca de senha.
        </p>
        <p>
          Os acessos somem no prazo de 90 dias, e os registros de operação continuam no histórico do
          porto, com um código que não leva mais a ninguém.
        </p>
        <p>
          Se não conseguir entrar ou tiver outra dúvida, escreva para{' '}
          <a href={`mailto:${CONTATO}`} className={`break-words ${ESTILO_DO_LINK}`}>
            {CONTATO}
          </a>{' '}
          com o seu nome de usuário, de preferência pelo e-mail da conta. Antes de atender, vamos
          confirmar que ela é sua. Nunca envie a senha.
        </p>
      </Secao>
    </main>
  )
}

function Secao({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section className="grid gap-3">
      <h2>{titulo}</h2>
      {children}
    </section>
  )
}

function Lista({ children }: { children: ReactNode }) {
  return <ul className="grid list-disc gap-2 pl-5">{children}</ul>
}
