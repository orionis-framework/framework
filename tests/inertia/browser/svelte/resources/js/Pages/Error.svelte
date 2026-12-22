<script lang="ts">
  import { Link } from '@inertiajs/svelte'

  let { status, message }: { status: number, message: string } = $props()
</script>

<svelte:head><title>Request failed</title></svelte:head>
<main>
  <h1>{status}</h1>
  <p>{message}</p>
  <Link href="/">Back home</Link>
</main>
