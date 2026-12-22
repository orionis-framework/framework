import 'vite/modulepreload-polyfill'
import '../css/app.css'
import { createInertiaApp } from '@inertiajs/svelte'

createInertiaApp({
  id: 'app',
  pages: './Pages',
  live: import.meta.env.SSR ? undefined : {
    socketId: () => 'browser-test',
    subscribe(channel, event, handler) {
      if (event !== 'changed') return () => {}
      const shared = channel.type === 'public' && channel.name === 'activity'
      const own = channel.type === 'private' && /^[a-f0-9]{24}$/.test(channel.name)
      if (!shared && !own) return () => {}
      const source = new EventSource(shared ? '/stream' : '/progress?room=' + channel.name)
      source.addEventListener(event, raw => {
        if (shared) source.close()
        handler(JSON.parse((raw as MessageEvent).data))
      })
      source.addEventListener('end', () => source.close())
      return () => source.close()
    },
  },
})
