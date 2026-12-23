import { Head, Link } from '@inertiajs/react'

export default function ErrorPage({ status, message }: Readonly<{ status: number, message: string }>) {
  return (
    <main>
      <Head title="Request failed" />
      <h1>{status}</h1>
      <p>{message}</p>
      <Link href="/">Back home</Link>
    </main>
  )
}
