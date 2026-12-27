import 'vite/modulepreload-polyfill'
import '../css/app.css'
import { createInertiaApp } from '@inertiajs/react'
import { flushSync } from 'react-dom'
import { createRoot, hydrateRoot } from 'react-dom/client'

createInertiaApp({
  id: 'app',
  pages: './Pages',
  setup({ el, App, props }) {
    const app = <App {...props} />
    if (!el) return app
    if (Object.hasOwn(el.dataset, 'serverRendered')) {
      hydrateRoot(el, app)
      return
    }
    // Install Inertia's swap handler before fast deferred responses can arrive.
    const root = createRoot(el)
    flushSync(() => root.render(app))
  },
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
