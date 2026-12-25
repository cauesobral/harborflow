import '@fontsource/barlow/latin-400.css'
import '@fontsource/barlow/latin-500.css'
import '@fontsource/barlow/latin-600.css'
import '@fontsource/barlow-semi-condensed/latin-600.css'
import '@fontsource/barlow-semi-condensed/latin-700.css'
import './estilos/global.css'

import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import { App } from '@/app/App'
import { Provedores } from '@/app/Provedores'
import { retomarIdioma } from '@/idiomas'

const raiz = document.getElementById('raiz')
if (!raiz) throw new Error('Elemento #raiz não encontrado')

await retomarIdioma()
createRoot(raiz).render(
  <StrictMode>
    {/* Em transição, uma caixa ligada ao endereço (filtros do Histórico) desmarcaria por um instante */}
    <BrowserRouter useTransitions={false}>
      <Provedores>
        <App />
      </Provedores>
    </BrowserRouter>
  </StrictMode>,
)
