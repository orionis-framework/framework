<script lang="ts">
  import { Form, Link, page } from '@inertiajs/svelte'

  let { hint }: { hint?: string } = $props()
</script>

<svelte:head><title>Reports</title></svelte:head>
<main>
  <small>Orionis · Svelte</small>
  <h1>Reports</h1>
  <p>{hint ?? 'Loading…'}</p>
  <Form action="/reports" method="post" resetOnSuccess>
    {#snippet children({ errors, processing, validate })}
      <label for="title">Report title</label>
      <input id="title" name="title" maxlength="80" aria-invalid={!!errors.title} />
      {#if errors.title}<span role="alert">{errors.title}</span>{/if}
      <button type="button" onclick={() => validate('title')}>Check title</button>
      <button type="submit" disabled={processing}>Send report</button>
    {/snippet}
  </Form>
  {#if page.flash?.notice}<p role="status">{page.flash.notice}</p>{/if}
  <Link href="/">Back home</Link>
</main>
