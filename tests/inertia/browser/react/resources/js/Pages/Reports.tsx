import { Form, Head, Link, usePage } from '@inertiajs/react'

export default function Reports({ hint }: Readonly<{ hint?: string }>) {
  const { notice } = usePage().flash ?? {}
  return (
    <main>
      <Head title="Reports" />
      <small>Orionis · React</small>
      <h1>Reports</h1>
      <p>{hint ?? 'Loading…'}</p>
      <Form action="/reports" method="post" resetOnSuccess>
        {({ errors, processing, validate }) => (
          <>
            <label htmlFor="title">Report title</label>
            <input id="title" name="title" maxLength={80} aria-invalid={!!errors.title} />
            {errors.title && <span role="alert">{errors.title}</span>}
            <button type="button" onClick={() => validate('title')}>Check title</button>
            <button type="submit" disabled={processing}>Send report</button>
          </>
        )}
      </Form>
      {typeof notice === 'string' && <p><output>{notice}</output></p>}
      <Link href="/">Back home</Link>
    </main>
  )
}
