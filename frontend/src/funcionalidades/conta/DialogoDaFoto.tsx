import { useState } from 'react'
import type { Conta } from '@/api/cliente'
import { useAvisar } from '@/componentes/Avisos'
import { Botao } from '@/componentes/Botao'
import { Campo } from '@/componentes/Campo'
import { DialogoDeFormulario } from '@/componentes/Dialogo'
import { Avatar } from './Avatar'
import { useMudarFoto } from './consultas'
import { enderecoDaFoto, reduzirFoto } from './reduzirFoto'

export function DialogoDaFoto({ conta, aoFechar }: { conta: Conta; aoFechar: () => void }) {
  const mudar = useMudarFoto()
  const avisar = useAvisar()
  const [nova, setNova] = useState<string>()
  const [erro, setErro] = useState<string>()

  const escolher = async (arquivo?: File) => {
    setNova(undefined)
    setErro(undefined)
    if (!arquivo) return
    try {
      setNova(await reduzirFoto(arquivo))
    } catch {
      setErro('Não foi possível abrir este arquivo. Escolha uma imagem JPEG, PNG ou WebP.')
    }
  }
  const salvar = (imagem: string | null) =>
    mudar.mutate(imagem, {
      onSuccess: () => {
        aoFechar()
        avisar(imagem ? 'Imagem atualizada.' : 'Imagem removida.')
      },
    })

  return (
    <DialogoDeFormulario
      titulo="Alterar imagem da conta"
      acao="Salvar"
      ocupado={mudar.isPending}
      desabilitado={!nova}
      erro={mudar.error?.message}
      aoEnviar={() => nova && salvar(nova)}
      aoFechar={aoFechar}
    >
      <div className="flex flex-wrap items-center gap-5">
        <Avatar conta={conta} tamanho="grande" previa={nova && enderecoDaFoto(nova)} />
        <div className="grid min-w-0 flex-1 basis-60 justify-items-start gap-3">
          <Campo
            rotulo="Escolher imagem"
            type="file"
            accept="image/*"
            dica="Usamos o centro da imagem. Só você a vê."
            erro={erro}
            onChange={(evento) => escolher(evento.target.files?.[0])}
          />
          {conta.foto_em && (
            <Botao
              variante="secundario"
              tamanho="pequeno"
              ocupado={mudar.isPending}
              onClick={() => salvar(null)}
            >
              Remover imagem
            </Botao>
          )}
        </div>
      </div>
    </DialogoDeFormulario>
  )
}
