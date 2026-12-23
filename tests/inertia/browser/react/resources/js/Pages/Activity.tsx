import { router } from '@inertiajs/react'

type Props = {
  cursor: { data: { id: number }[] }
  totals: { count: number }[]
  revision: string
  untouched: string
}

function load(batch: number) {
  router.get('/activity', { batch }, {
    only: ['cursor', 'totals'],
    reset: batch === 1 ? ['cursor', 'totals'] : [],
    preserveState: true,
  })
}

export default function Activity({ cursor, totals, revision, untouched }: Readonly<Props>) {
  return (
    <main>
      <p data-testid="live">{revision} {untouched}</p>
      <p data-testid="cursor">{cursor.data.map(item => item.id).join(',')}</p>
      <p data-testid="totals">{totals.map(item => item.count).join(',')}</p>
      <button onClick={() => load(2)}>Load next</button>
      <button onClick={() => load(1)}>Reset</button>
    </main>
  )
}
