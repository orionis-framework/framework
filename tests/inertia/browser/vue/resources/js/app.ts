import 'vite/modulepreload-polyfill'
import '../css/app.css'
import { createInertiaApp } from '@inertiajs/vue3'

let connectionId = 'browser-test'
let change: ((connected: boolean) => void) | undefined

createInertiaApp({
  id: 'app',
  pages: './Pages',
  live: import.meta.env.SSR ? undefined : {
    socketId: () => connectionId,
    onStatusChange(callback) {
      change = callback
      return () => { change = undefined }
    },
    subscribe(channel, event, handler) {
      if (event !== 'changed') return () => {}
      const shared = channel.type === 'public' && channel.name === 'activity'
      const own = channel.type === 'private' && /^[a-f0-9]{24}$/.test(channel.name)
      if (!shared && !own) return () => {}
      const source = new EventSource(shared ? '/stream' : '/progress?room=' + channel.name)
      // Only the distributed fixture supplies connection identity and retries.
      if (own && typeof channel.params?.connection === 'string') {
        connectionId = channel.params.connection
        source.onopen = () => change?.(true)
        source.onerror = () => change?.(false)
      }
      source.addEventListener(event, raw => {
        if (shared) source.close()
        handler(JSON.parse((raw as MessageEvent).data))
      })
      source.addEventListener('end', () => source.close())
      return () => source.close()
    },
  },
})
