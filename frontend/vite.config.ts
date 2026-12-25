import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// O navegador fala só com o Vite, que encaminha /api. Assim o cookie da sessão funciona sem CORS.
const proxy = { '/api': process.env.API_URL ?? 'http://localhost:8000' }

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: { proxy },
  // Os testes no navegador passam os cabeçalhos do site publicado, para conferir a CSP
  preview: { proxy, headers: JSON.parse(process.env.CABECALHOS ?? '{}') },
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.{ts,tsx}'],
    setupFiles: './src/testes/preparar.ts',
    coverage: {
      include: ['src/**/*.{ts,tsx}'],
      exclude: ['src/**/*.test.{ts,tsx}', 'src/testes/**', 'src/api/tipos.gerados.ts'],
      // O Sonar analisa o repositório inteiro e procura os arquivos a partir da raiz
      reporter: ['text-summary', ['lcov', { projectRoot: '..' }]],
    },
  },
})
