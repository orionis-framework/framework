import { mkdirSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'

export const clientDir = 'storage/app/public/build'
export const assetsDir = clientDir + '/assets'
export const manifestFile = 'storage/inertia/client/manifest.json'

/** Keep the browser fixtures independent of the Orionis npm plugin. */
export function fixtureBuild(entry) {
  return {
    name: 'orionis:browser-fixture',
    apply: 'build',
    config(_, { isSsrBuild }) {
      return {
        build: {
          outDir: isSsrBuild ? 'storage/inertia/ssr' : clientDir,
          manifest: false,
          sourcemap: false,
          rolldownOptions: {
            input: entry,
            output: isSsrBuild ? { entryFileNames: 'server.mjs' } : {},
          },
        },
      }
    },
    writeBundle() {
      const { config, manifest: chunks } = this.environment
      if (config.build.ssr) return
      if (!chunks?.[entry]?.isEntry) throw new Error('Missing browser entry in the Vite manifest')
      const target = join(config.root, manifestFile)
      mkdirSync(dirname(target), { recursive: true })
      writeFileSync(target, JSON.stringify(chunks), { mode: 0o600 })
    },
  }
}
