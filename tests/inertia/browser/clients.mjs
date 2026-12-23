import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const command = process.argv[2]
if (!['ci', 'build', 'build:ssr', 'check'].includes(command)) throw new Error('Unknown operation')
for (const name of ['vue', 'react', 'svelte']) {
  const args = command === 'ci' ? ['ci'] : ['run', command]
  const child = spawnSync(process.execPath, [process.env.npm_execpath, ...args], {
    cwd: fileURLToPath(new URL(`./${name}/`, import.meta.url)),
    stdio: 'inherit',
  })
  if (child.status !== 0) process.exit(child.status ?? 1)
}
