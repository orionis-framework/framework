<script setup lang="ts">
import { router } from '@inertiajs/vue3'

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

defineProps<Props>()
</script>

<template>
  <main>
    <p data-testid="live">{{ revision }} {{ untouched }}</p>
    <p data-testid="cursor">{{ cursor.data.map(item => item.id).join(',') }}</p>
    <p data-testid="totals">{{ totals.map(item => item.count).join(',') }}</p>
    <button @click="load(2)">Load next</button>
    <button @click="load(1)">Reset</button>
  </main>
</template>
