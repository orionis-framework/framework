import { defineConfig } from '@playwright/test'
import { join } from 'node:path'
import { randomUUID } from 'node:crypto'
import { assetsDir } from './fixture-build.mjs'

const { APP_ROOT: root, ADAPTER: adapter, BROWSER_MODE: mode } = process.env
if (!root || !adapter || !mode) throw new Error('Launch through npm test or npm run test:ssr')
const port = mode === 'live' ? 18845 : 18745
const backend = `http://127.0.0.1:${port}`
const ssrURL = 'http://127.0.0.1:13714'
const viteURL = 'http://127.0.0.1:5173'
const dev = mode === 'dev'
const renderer = mode === 'renderer'
const live = mode === 'live'
const prefix = randomUUID()
const command = process.env.ORIONIS_WHEEL === '1'
  ? 'granian'
  : `uv run --project "${join(import.meta.dirname, '../../..')}" --no-sync granian`
const ssr = renderer || mode === 'ssr'
const servers = []

if (dev) servers.push({
  command: 'node node_modules/vite/bin/vite.js',
  cwd: adapter,
  env: { BACKEND_ORIGIN: backend },
  url: viteURL + '/@vite/client',
})
if (ssr) servers.push({
  command: 'npm run ssr',
  cwd: adapter,
  url: ssrURL + '/health',
})
const ports = renderer ? [] : [port]
if (live) ports.push(port + 1)
for (const httpPort of ports) servers.push({
  cwd: root,
  command: [
    `${command} --interface asgi --host 127.0.0.1`,
    `--port ${httpPort} --workers 1 --working-dir "${root}"`,
    dev ? '' : `--static-path-route /build/assets --static-path-mount "${join(root, assetsDir)}"`,
    'application:app',
  ].join(' '),
  env: {
    APP_DEBUG: dev ? 'True' : 'False',
    APP_ENV: dev ? 'development' : 'production',
    APP_URL: `http://127.0.0.1:${httpPort}`,
    ...(live ? { LIVE_NAMESPACE: prefix } : {}),
    PYTHONDONTWRITEBYTECODE: '1',
    PYTHONUTF8: '1',
    INERTIA_ENTRY: adapter === 'react' ? 'resources/js/app.tsx' : 'resources/js/app.ts',
    INERTIA_SSR_URL: ssr ? ssrURL : '',
    INERTIA_DEV_ORIGIN: dev ? viteURL : '',
  },
  url: `http://127.0.0.1:${httpPort}/up`,
})

const spec = renderer || live ? mode : 'navigation'
export default defineConfig({
  testDir: './specs',
  outputDir: live ? 'test-results-live' : 'test-results',
  testMatch: `${spec}.spec.mjs`,
  timeout: 30000,
  expect: { timeout: 8000 },
  // Keep cold SSR imports inside the renderer budget on small CI workers.
  workers: ssr || live ? 1 : 2,
  retries: 0,
  reporter: 'list',
  use: {
    baseURL: renderer ? ssrURL : backend,
    // Do not persist browser state, headers or transfer URLs on failure.
    trace: 'off',
    screenshot: 'off',
    video: 'off',
  },
  webServer: servers.map(server => ({
    ...server,
    timeout: 30000,
    reuseExistingServer: false,
  })),
  projects: renderer ? [{ name: adapter }] :
    ['chromium', 'firefox', 'webkit'].map(browserName => ({
      name: `${adapter}-${mode}-${browserName}`,
      use: { browserName },
    })),
})
