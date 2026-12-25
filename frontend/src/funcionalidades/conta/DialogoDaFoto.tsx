import { t } from 'i18next'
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
      setErro(t('foto.invalida'))
    }
  }
  const salvar = (imagem: string | null) =>
    mudar.mutate(imagem, {
      onSuccess: () => {
        aoFechar()
        avisar(imagem ? t('foto.atualizada') : t('foto.removida'))
      },
    })

  return (
    <DialogoDeFormulario
      titulo={t('conta.alterarImagem')}
      acao={t('geral.salvar')}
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
            rotulo={t('foto.escolher')}
            type="file"
            accept="image/*"
            dica={t('foto.dica')}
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
              {t('foto.remover')}
            </Botao>
          )}
        </div>
      </div>
    </DialogoDeFormulario>
  )
}
