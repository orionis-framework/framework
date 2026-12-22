import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import inertia from '@inertiajs/vite'

const entry = 'resources/js/app.ts'
const host = '127.0.0.1'
const port = Number(process.env.VITE_PORT ?? 5173)

export default defineConfig(({ command, isSsrBuild }) => ({
  publicDir: false,
  optimizeDeps: {
    entries: [entry, 'resources/js/Pages/*.vue'],
    include: ['vue', '@inertiajs/vue3'],
  },
  base: command === 'serve' ? '/' : '/build/',
  plugins: [
    inertia({
      ssr: isSsrBuild ? {
        entry,
        host,
        port: Number(process.env.SSR_PORT ?? 13714),
        sourcemap: false,
        formatErrors: false,
      } : false,
    }),
    vue(),
  ],
  server: {
    host,
    port,
    strictPort: true,
    warmup: { clientFiles: [entry] },
    fs: { allow: ['resources/js', 'resources/css', 'node_modules'] },
    origin: `http://${host}:${port}`,
    cors: { origin: process.env.BACKEND_ORIGIN ?? 'http://127.0.0.1:8000' },
  },
  build: {
    outDir: isSsrBuild ? 'storage/inertia/ssr' : 'public/build',
    manifest: !isSsrBuild,
    sourcemap: false,
    rolldownOptions: {
      input: entry,
      output: isSsrBuild ? { entryFileNames: 'server.mjs' } : {},
    },
  },
}))
