<script setup lang="ts">
import { Head, Link } from '@inertiajs/vue3'
</script>

<template>
  <Head title="Orionis" />
  <main>
    <small>Inertia · Vue</small>
    <h1>Orionis</h1>
    <p>One application, from Python routes to interactive pages. Try an example with a validated form.</p>
    <Link href="/reports" class="action">Open reports</Link>
    <Link href="/restricted">Restricted</Link>
  </main>
</template>
