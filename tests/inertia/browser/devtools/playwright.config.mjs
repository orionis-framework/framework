import { join } from 'node:path'
import { defineConfig } from '@playwright/test'

const app = join(process.env.LAB, 'app')
const origin = 'http://127.0.0.1:18653'
const vite = 'http://127.0.0.1:5163'
export default defineConfig({
  testMatch: 'panel.spec.mjs',
  outputDir: join(process.env.LAB, 'output'),
  timeout: 45000,
  retries: 0,
  workers: 1,
  reporter: 'list',
  expect: { timeout: 8000 },
  use: { baseURL: origin, trace: 'off', screenshot: 'off', video: 'off' },
  webServer: [
    {
      command: 'node node_modules/vite/bin/vite.js',
      cwd: join(import.meta.dirname, '../vue'),
      env: { BACKEND_ORIGIN: origin, VITE_PORT: '5163' },
      url: vite + '/@vite/client',
      reuseExistingServer: false,
    },
    {
      command: 'granian --interface asgi --host 127.0.0.1 --port 18653 --workers 1 application:app',
      cwd: app,
      env: {
        APP_ENV: 'development', APP_DEBUG: 'True', APP_URL: origin,
        INERTIA_ENTRY: 'resources/js/app.ts', INERTIA_DEV_ORIGIN: vite,
        PYTHONDONTWRITEBYTECODE: '1', PYTHONUTF8: '1',
      },
      url: origin + '/up',
      reuseExistingServer: false,
    },
  ],
})
