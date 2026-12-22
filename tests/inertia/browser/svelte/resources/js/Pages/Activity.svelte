<script lang="ts">
  import { router } from '@inertiajs/svelte'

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

  let { cursor, totals, revision, untouched }: Props = $props()
</script>

<main>
  <p data-testid="live">{revision} {untouched}</p>
  <p data-testid="cursor">{cursor.data.map(item => item.id).join(',')}</p>
  <p data-testid="totals">{totals.map(item => item.count).join(',')}</p>
  <button onclick={() => load(2)}>Load next</button>
  <button onclick={() => load(1)}>Reset</button>
</main>
