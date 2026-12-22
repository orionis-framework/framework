import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'

// Resolve Vite from the application that owns the checked local executable.
const require = createRequire(process.argv[2])
const { createServer } = await import(pathToFileURL(require.resolve('vite')).href)
const backend = new URL(process.env.BACKEND_ORIGIN)
const origins = [backend.origin]

// Preserve the exact port and keep other loopback applications isolated.
if (backend.hostname === '127.0.0.1' || backend.hostname === 'localhost') {
  backend.hostname = backend.hostname === 'localhost' ? '127.0.0.1' : 'localhost'
  origins.push(backend.origin)
}

const vite = await createServer({
  clearScreen: false,
  server: {
    host: '127.0.0.1',
    port: Number(process.env.VITE_PORT),
    strictPort: process.argv[3] === 'strict',
    cors: { origin: origins },
    open: false,
  },
})

// Vite closes its HTTP server on stdin EOF. Drain the pipe even without a TTY.
process.stdin.resume()
await vite.listen()
