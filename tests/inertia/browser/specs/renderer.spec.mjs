import { expect, test } from '@playwright/test'

test('SSR renders the same page once and preserves the JSON payload', async ({ request }) => {
  const canary = '\u2028\u2029\u00f1</script><script>throw 1</script>'
  const page = {
    component: 'Reports',
    url: '/reports',
    props: { errors: {}, hint: 'Rendered by Node', canary },
    version: 'test',
  }
  const response = await request.post('/render', { data: page })
  expect(response.ok()).toBeTruthy()
  const { head, body } = await response.json()
  expect(Array.isArray(head)).toBeTruthy()
  expect(body.match(/id="app"/g)).toHaveLength(1)
  expect(body).toContain('data-server-rendered="true"')
  expect(body).toContain('Rendered by Node')
  expect(body).not.toContain(canary)
  const json = body.match(/<script[^>]*data-page="app"[^>]*>(.*?)<\/script>/s)?.[1]
  expect(JSON.parse(json)).toMatchObject(page)
})
