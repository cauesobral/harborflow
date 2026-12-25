type Opcao<Id extends string> = { id: Id; nome: string }

type Props<Id extends string> = {
  legenda: string
  opcoes: Opcao<Id>[]
  escolhida: Id
  aoEscolher: (id: Id) => void
}

/**
 * Botões em que só um fica marcado, com o mesmo desenho das abas do cabeçalho.
 * Sobre o creme, quem usa troca `--fundo-da-aba` por branco.
 */
export function AbasDeEscolha<Id extends string>({
  legenda,
  opcoes,
  escolhida,
  aoEscolher,
}: Props<Id>) {
  return (
    <fieldset aria-label={legenda} className="flex min-w-0 flex-wrap gap-1">
      {opcoes.map(({ id, nome }) => (
        <button
          key={id}
          type="button"
          aria-pressed={id === escolhida}
          onClick={() => aoEscolher(id)}
          className="min-h-11 rounded-md px-3 font-medium hover:bg-(--fundo-da-aba) aria-pressed:bg-(--fundo-da-aba) aria-pressed:shadow-[inset_0_-3px_var(--color-laranja)]"
        >
          {nome}
        </button>
      ))}
    </fieldset>
  )
}
