const LADO = 256
const QUALIDADE = 0.85
const PREFIXO = 'data:image/jpeg;base64,'

/**
 * Corta o centro da imagem e a reduz a 256 × 256, com cerca de 20 KB, para caber no banco
 * gratuito. Desenhar de novo também descarta os dados escondidos na foto, como o local.
 */
export async function reduzirFoto(arquivo: File): Promise<string> {
  const imagem = await createImageBitmap(arquivo)
  const tela = document.createElement('canvas')
  tela.width = LADO
  tela.height = LADO
  const pincel = tela.getContext('2d')
  if (!pincel) throw new Error('Canvas indisponível')
  // O JPEG não tem transparência: sem o fundo, ela viraria preto
  pincel.fillStyle = 'white'
  pincel.fillRect(0, 0, LADO, LADO)
  pincel.imageSmoothingQuality = 'high'
  const corte = Math.min(imagem.width, imagem.height)
  const x = (imagem.width - corte) / 2
  const y = (imagem.height - corte) / 2
  pincel.drawImage(imagem, x, y, corte, corte, 0, 0, LADO, LADO)
  imagem.close()
  return tela.toDataURL('image/jpeg', QUALIDADE).slice(PREFIXO.length)
}

export const enderecoDaFoto = (base64: string) => PREFIXO + base64
