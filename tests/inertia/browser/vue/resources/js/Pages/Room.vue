<script setup lang="ts">
import { Link } from '@inertiajs/vue3'

defineProps<{ revision: number, organization: string }>()
</script>

<template>
  <main>
    <h1>{{ organization }}</h1>
    <p data-testid="revision">{{ revision }}</p>
    <Link href="/">Leave board</Link>
  </main>
</template>
