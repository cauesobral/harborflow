import { defineConfig, devices } from '@playwright/test'

/** Site e API de verdade, com um banco próprio e a previsão do tempo falsa. Precisa do MongoDB. */
export default defineConfig({
  testDir: './testes',
  workers: 1, // os testes compartilham o banco
  forbidOnly: !!process.env.CI,
  reporter: process.env.CI ? 'github' : 'list',
  use: {
    baseURL: 'http://localhost:4173',
    locale: 'pt-BR',
    timezoneId: 'America/Sao_Paulo',
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: devices['Desktop Chrome'] }],
  webServer: [
    {
      command: 'uv run python -m tests.servidor_do_navegador',
      cwd: '../backend',
      url: 'http://localhost:8001/api/v1/saude',
    },
    {
      command: 'npm run build && npm run preview -- --port 4173 --strictPort',
      url: 'http://localhost:4173',
      env: { API_URL: 'http://localhost:8001' },
    },
  ],
})
