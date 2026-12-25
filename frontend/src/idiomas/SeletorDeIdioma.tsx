import { t } from 'i18next'
import { useEffect, useId } from 'react'
import { useAvisar } from '@/componentes/Avisos'
import { usePainelSuspenso } from '@/componentes/usePainelSuspenso'
import { escolherIdioma, IDIOMAS, type Idioma, idiomaAtual } from '.'
import { Bandeira } from './Bandeira'

const LUGARES = {
  /** No canto do cabeçalho: só a bandeira, e a lista abre para baixo. */
  cabecalho: { raiz: '', lista: 'top-full right-0 mt-1' },
  /** No fim de uma página: com o nome do idioma, e a lista abre para cima. */
  rodape: { raiz: 'justify-self-center', lista: 'bottom-full left-1/2 mb-1 -translate-x-1/2' },
}

/** A troca refaz as telas, e o botão novo recebe o foco que o antigo tinha. */
let devolverFoco = false

export function SeletorDeIdioma({ lugar }: { lugar: keyof typeof LUGARES }) {
  const id = useId()
  const { raiz, botao, aberto, setAberto } = usePainelSuspenso<HTMLDivElement>()
  const avisar = useAvisar()
  const atual = idiomaAtual()
  const estilo = LUGARES[lugar]

  useEffect(() => {
    if (devolverFoco) botao.current?.focus()
    devolverFoco = false
  }, [botao])

  const escolher = async (idioma: Idioma) => {
    setAberto(false)
    botao.current?.focus()
    if (idioma === atual) return
    devolverFoco = true
    try {
      await escolherIdioma(idioma)
    } catch {
      devolverFoco = false
      avisar(t('erros.semConexao'))
    }
  }

  return (
    <div ref={raiz} className={`relative ${estilo.raiz}`}>
      <button
        ref={botao}
        type="button"
        aria-label={t('geral.idioma', { nome: IDIOMAS[atual].nome })}
        aria-expanded={aberto}
        aria-controls={aberto ? id : undefined}
        onClick={() => setAberto(!aberto)}
        className="flex min-h-11 min-w-11 items-center justify-center gap-2 rounded-md px-1.5 text-tinta hover:bg-creme"
      >
        <Bandeira idioma={atual} />
        {lugar === 'rodape' && IDIOMAS[atual].nome}
      </button>
      {aberto && (
        <ul
          id={id}
          aria-label={t('geral.idiomas')}
          className={`absolute z-20 w-44 rounded-md border border-linha bg-white p-2 text-tinta shadow-lg ${estilo.lista}`}
        >
          {(Object.keys(IDIOMAS) as Idioma[]).map((idioma) => (
            <li key={idioma}>
              <button
                type="button"
                lang={idioma}
                aria-current={idioma === atual ? 'true' : undefined}
                onClick={() => escolher(idioma)}
                className="flex min-h-11 w-full items-center gap-3 rounded-md px-3 text-left font-medium hover:bg-creme aria-[current=true]:bg-creme"
              >
                <Bandeira idioma={idioma} />
                {IDIOMAS[idioma].nome}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
