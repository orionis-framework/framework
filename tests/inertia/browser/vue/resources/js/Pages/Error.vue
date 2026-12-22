<script setup lang="ts">
import { Head, Link } from '@inertiajs/vue3'

defineProps<{ status: number, message: string }>()
</script>

<template>
  <Head title="Request failed" />
  <main>
    <h1>{{ status }}</h1>
    <p>{{ message }}</p>
    <Link href="/">Back home</Link>
  </main>
</template>
