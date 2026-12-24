import { type ComponentProps, type ReactNode, useId } from 'react'

const ESTILO =
  'min-h-11 w-full rounded-md border-[1.5px] border-suave bg-white px-3 py-2 font-normal aria-invalid:border-erro'

type Comum = { rotulo: string; dica?: string; erro?: string }

function Moldura({
  id,
  rotulo,
  dica,
  erro,
  children,
}: Comum & { id: string; children: ReactNode }) {
  return (
    <div className="grid content-start gap-1">
      <label htmlFor={id} className="font-medium">
        {rotulo}
      </label>
      {children}
      {(erro || dica) && (
        <span id={`${id}-nota`} className={`text-sm ${erro ? 'text-erro' : 'text-suave'}`}>
          {erro ?? dica}
        </span>
      )}
    </div>
  )
}

function atributos(id: string, { dica, erro }: Pick<Comum, 'dica' | 'erro'>) {
  return {
    id,
    'aria-invalid': erro ? true : undefined,
    'aria-describedby': erro || dica ? `${id}-nota` : undefined,
    className: ESTILO,
  }
}

export function Campo({ rotulo, dica, erro, ...resto }: Comum & ComponentProps<'input'>) {
  const id = useId()
  return (
    <Moldura id={id} rotulo={rotulo} dica={dica} erro={erro}>
      <input {...atributos(id, { dica, erro })} {...resto} />
    </Moldura>
  )
}

export function Selecao({ rotulo, dica, erro, ...resto }: Comum & ComponentProps<'select'>) {
  const id = useId()
  return (
    <Moldura id={id} rotulo={rotulo} dica={dica} erro={erro}>
      <select {...atributos(id, { dica, erro })} {...resto} />
    </Moldura>
  )
}

export function MensagemDeErro({ children }: { children?: ReactNode }) {
  if (!children) return null
  return (
    <p role="alert" className="font-medium text-erro">
      {children}
    </p>
  )
}

export function MarcarOpcao({ rotulo, ...resto }: { rotulo: string } & ComponentProps<'input'>) {
  return (
    <label className="flex min-h-10 w-fit items-center gap-2.5">
      <input type="checkbox" className="size-5 accent-marrom" {...resto} />
      {rotulo}
    </label>
  )
}
