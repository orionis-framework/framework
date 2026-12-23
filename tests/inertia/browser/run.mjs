import { cpSync, existsSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { randomBytes } from 'node:crypto'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { spawnSync } from 'node:child_process'
import { assetsDir, clientDir, manifestFile } from './fixture-build.mjs'

const choices = ['vue', 'react', 'svelte']
const mode = process.argv[2]
if (!['csr', 'ssr', 'dev', 'renderer', 'live'].includes(mode)) throw new Error('Unknown execution mode')
const live = mode === 'live'
const selected = live ? 'vue' : process.env.ADAPTER
const profiles = selected ? [selected] : choices
for (const adapter of profiles) {
  if (!choices.includes(adapter)) throw new Error('Unknown adapter')
  const app = mkdtempSync(join(tmpdir(), 'orionis browser '))
  try {
    cpSync(live ? 'live' : 'fixture', app, { recursive: true })
    if (live) {
      const key = randomBytes(32).toString('base64')
      writeFileSync(join(app, '.env'), `APP_KEY="base64:${key}"\n`, { mode: 0o600 })
    }
    if (mode !== 'dev') {
      if (existsSync(join(adapter, clientDir, '.vite/manifest.json'))) {
        throw new Error('Found a Vite manifest on the public disk')
      }
      cpSync(join(adapter, assetsDir), join(app, assetsDir), { recursive: true })
      cpSync(join(adapter, manifestFile), join(app, manifestFile))
    }
    const run = spawnSync(process.execPath, [
      'node_modules/@playwright/test/cli.js', 'test', ...process.argv.slice(3),
    ], {
      env: { ...process.env, ADAPTER: adapter, APP_ROOT: app, BROWSER_MODE: mode },
      stdio: 'inherit',
    })
    if (run.error) throw run.error
    if (run.status !== 0) {
      process.exitCode = run.status ?? 1
      break
    }
  } finally {
    rmSync(app, { recursive: true, force: true, maxRetries: 5 })
  }
}
