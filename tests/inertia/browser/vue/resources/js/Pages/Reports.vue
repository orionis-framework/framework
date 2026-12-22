<script setup lang="ts">
import { Form, Head, Link, usePage } from '@inertiajs/vue3'

defineProps<{ hint?: string }>()
const page = usePage()
</script>

<template>
  <Head title="Reports" />
  <main>
    <small>Orionis · Vue</small>
    <h1>Reports</h1>
    <p>{{ hint ?? 'Loading…' }}</p>
    <Form action="/reports" method="post" reset-on-success v-slot="{ errors, processing, validate }">
      <label for="title">Report title</label>
      <input id="title" name="title" maxlength="80" :aria-invalid="!!errors.title" />
      <span role="alert" v-if="errors.title">{{ errors.title }}</span>
      <button type="button" @click="validate('title')">Check title</button>
      <button type="submit" :disabled="processing">Send report</button>
    </Form>
    <p role="status" v-if="page.flash?.notice">{{ page.flash.notice }}</p>
    <Link href="/">Back home</Link>
  </main>
</template>
