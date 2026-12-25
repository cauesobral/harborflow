/** Nome em uma linha só. Na página em árabe, um nome em letras latinas é cortado no fim dele. */
export function NomeCortado({ children }: { children: string }) {
  return (
    <span dir="auto" className="inline-block max-w-full truncate align-top">
      {children}
    </span>
  )
}
