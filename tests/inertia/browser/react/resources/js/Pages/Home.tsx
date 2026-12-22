import { Head, Link } from '@inertiajs/react'

export default function Home() {
  return (
    <>
      <Head title="Orionis" />
      <main>
        <small>Inertia · React</small>
        <h1>Orionis</h1>
        <p>One application, from Python routes to interactive pages. Try an example with a validated form.</p>
        <Link href="/reports" className="action">Open reports</Link>
        <Link href="/restricted">Restricted</Link>
      </main>
    </>
  )
}
