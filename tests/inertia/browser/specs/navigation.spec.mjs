import { test as runner, expect } from '@playwright/test'

const ssr = process.env.BROWSER_MODE === 'ssr'
const dev = process.env.BROWSER_MODE === 'dev'
const hint = 'Enter a title with 3 to 80 characters.'
const isHintResponse = response => response.request().headers()['x-inertia-partial-data'] === 'hint'

const test = runner.extend({
  page: async ({ page, context, baseURL }, use) => {
    const errors = []
    context.on('page', opened => observe(opened))
    function observe(tab) {
      tab.on('pageerror', error => errors.push(error.name))
      tab.on('console', msg => {
        if (/hydration (failed|mismatch)|hydration completed but contains mismatches/i.test(msg.text())) {
          errors.push('hydration mismatch')
        }
        if (/flushSync was called from inside a lifecycle method/i.test(msg.text())) {
          errors.push('React flushSync during render')
        }
      })
      tab.on('request', request => {
        const origin = new URL(request.url()).origin
        if (origin !== baseURL && !(dev && origin === 'http://127.0.0.1:5173')) {
          errors.push('unexpected origin')
        }
      })
    }
    observe(page)
    await use(page)
    expect(errors).toEqual([])
  },
})

async function openForm(page) {
  await page.goto('/reports')
  await expect(page.getByText(hint)).toBeVisible()
}

async function submit(page, value) {
  await page.getByLabel('Report title').fill(value)
  // The redirect can show the flash before its deferred hint finishes loading.
  // A reload or another submission would cancel that request in WebKit.
  const [deferred] = await Promise.all([
    page.waitForResponse(isHintResponse),
    page.getByRole('button', { name: 'Send report' }).click(),
  ])
  expect((await deferred.json()).props.hint).toBe(hint)
  await expect(page.getByText(hint)).toBeVisible()
}

test('initial HTML is useful to a non-JS agent and does not share a cache entry', async ({ page }) => {
  const response = await page.request.get('/')
  expect(response.status()).toBe(200)
  const headers = response.headers()
  expect(headers['content-type']).toContain('text/html')
  expect(headers.vary.toLowerCase()).toContain('x-inertia')
  expect(headers['cache-control']).toContain('no-store')
  expect(headers['x-inertia']).toBeUndefined()
  const html = await response.text()
  expect(html.match(/data-page="app"/g)).toHaveLength(1)
  expect(html.match(/id="app"/g)).toHaveLength(1)
  expect(html.includes('data-server-rendered="true"')).toBe(ssr)
  expect(html.includes('Open reports')).toBe(ssr)
  expect(html.includes('/@vite/client')).toBe(dev)
  expect(html.includes('/build/assets/')).toBe(!dev)
  if (dev) {
    const internal = await page.request.get('http://127.0.0.1:5173/package-lock.json')
    expect([403, 404]).toContain(internal.status())
  }
  const api = await page.request.get('/api/status', { headers: { 'X-Inertia': 'true' } })
  expect(await api.json()).toEqual({ api: true })
  expect((await page.request.get('/build/.vite/manifest.json')).status()).toBe(404)
  expect((await page.request.get('/storage/inertia/client/manifest.json')).status()).toBe(404)
})

test('client mounts, navigates by JSON and loads deferred props without reloading', async ({ page }) => {
  const documents = []
  page.on('request', event => { if (event.isNavigationRequest()) documents.push(event.method()) })
  await page.goto('/')
  await expect(page).toHaveTitle('Orionis')
  const pageResponse = page.waitForResponse(response => {
    const headers = response.request().headers()
    return headers['x-inertia'] && !headers['x-inertia-partial-data']
  })
  const deferred = page.waitForResponse(isHintResponse)
  await page.getByRole('link', { name: 'Open reports' }).click()
  await expect(page.getByText(hint)).toBeVisible()
  const visit = await pageResponse
  expect(visit.headers()['x-inertia']).toBe('true')
  const content = await visit.json()
  expect(content).toMatchObject({ component: 'Reports', deferredProps: { default: ['hint'] } })
  expect(content.props).not.toHaveProperty('hint')
  expect((await (await deferred).json()).props.hint).toBe(hint)
  await page.getByRole('link', { name: 'Back home' }).click()
  await expect(page).toHaveTitle('Orionis')
  expect(documents).toEqual(['GET'])
})

test('precognition and invalid and valid form submissions keep state separate', async ({ page }) => {
  await openForm(page)
  const csrf = (await page.context().cookies()).find(cookie => cookie.name === 'XSRF-TOKEN')
  expect(csrf?.httpOnly).toBe(false)
  await page.getByLabel('Report title').fill('x')
  const check = page.waitForResponse(response => response.request().headers().precognition === 'true')
  await page.getByRole('button', { name: 'Check title' }).click()
  expect((await check).status()).toBe(422)
  await expect(page.getByRole('alert')).toBeVisible()
  const rejected = page.waitForResponse(response =>
    response.request().method() === 'POST' && !response.request().headers().precognition)
  const transfer = page.waitForResponse(response =>
    response.request().redirectedFrom()?.method() === 'POST')
  await submit(page, 'ab')
  expect((await rejected).status()).toBe(303)
  expect((await (await transfer).json()).props.errors.title).toBeTruthy()
  await expect(page.getByRole('button', { name: 'Send report' })).toBeEnabled()
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(page.getByLabel('Report title')).toHaveValue('ab')
  await submit(page, 'Annual report')
  await expect(page.getByRole('status')).toHaveText('Received: Annual report')
  await expect(page.getByRole('alert')).toHaveCount(0)
  await expect(page).toHaveURL(/\/reports$/)
  await page.reload()
  await expect(page.getByText(hint)).toBeVisible()
  await expect(page.getByRole('status')).toHaveCount(0)
})

test('two tabs sharing one cookie receive their own messages and clean URLs', async ({ page, context }) => {
  await openForm(page)
  const other = await context.newPage()
  await openForm(other)
  await Promise.all([submit(page, 'First tab'), submit(other, 'Second tab')])
  await expect(page.getByRole('status')).toHaveText('Received: First tab')
  await expect(other.getByRole('status')).toHaveText('Received: Second tab')
  for (const tab of [page, other]) {
    await expect(tab).toHaveURL(/\/reports$/)
    expect(await tab.evaluate(() => JSON.stringify(history.state).includes('_orionis_visit'))).toBe(false)
  }
})

test('browser handles a version mismatch by a single full navigation', async ({ page }) => {
  await page.goto('/')
  await expect(page).toHaveTitle('Orionis')
  let conflicts = 0
  const documents = []
  page.on('request', event => { if (event.isNavigationRequest()) documents.push(event.method()) })
  page.on('response', response => { if (response.status() === 409) conflicts++ })
  await page.route('**/reports', route => {
    const headers = route.request().headers()
    if (!headers['x-inertia'] || headers['x-inertia-partial-data']) return route.continue()
    return route.continue({ headers: { ...headers, 'x-inertia-version': 'stale' } })
  })
  await page.getByRole('link', { name: 'Open reports' }).click()
  await expect(page.getByText(hint)).toBeVisible()
  expect(conflicts).toBe(1)
  expect(documents).toEqual(['GET'])
})

test('a browser POST without a token fails and a multipart upload survives the redirect', async ({ page }) => {
  await openForm(page)
  const failed = await page.request.post('/reports', { data: { title: 'Forbidden' }, maxRedirects: 0 })
  expect(failed.status()).toBe(419)
  const result = await page.evaluate(async () => {
    const token = document.cookie.split('; ').find(value => value.startsWith('XSRF-TOKEN=')).slice(11)
    const body = new FormData()
    body.append('attachment', new File(['hello'], 'sample.txt', { type: 'text/plain' }))
    const version = JSON.parse(document.querySelector('script[data-page]').textContent).version
    const response = await fetch('/upload', {
      method: 'POST',
      body,
      headers: {
        'X-Inertia': 'true',
        'X-Inertia-Version': version,
        'X-XSRF-TOKEN': decodeURIComponent(token),
      },
    })
    return response.json()
  })
  expect(result).toMatchObject({
    url: '/reports',
    component: 'Reports',
    flash: { notice: 'Uploaded 5 bytes' },
  })
})

test('the native session guard rejects guests without exposing restricted data', async ({ page }) => {
  await page.goto('/')
  await expect(page).toHaveTitle('Orionis')
  const challenge = page.waitForResponse(response => new URL(response.url()).pathname === '/restricted')
  await page.getByRole('link', { name: 'Restricted' }).click()
  const denied = await challenge
  expect(denied.status()).toBe(401)
  const error = await denied.json()
  expect(error).toMatchObject({
    component: 'Error',
    props: { status: 401, message: 'Unauthorized' },
  })
  expect(error.props).not.toHaveProperty('hint')
  await expect(page.getByRole('heading', { name: '401' })).toBeVisible()
  await page.goBack()
  await expect(page).toHaveTitle('Orionis')
  await page.goForward()
  await expect(page.getByRole('heading', { name: '401' })).toBeVisible()
})

test('the initial document works with JavaScript disabled', async ({ browser, baseURL }) => {
  const page = await browser.newPage({ javaScriptEnabled: false, baseURL })
  try {
    await page.goto('/')
    await expect(page.locator('script[data-page="app"]')).toHaveCount(1)
    await expect(page.locator('#app')).toHaveCount(1)
    await expect(page.getByRole('link', { name: 'Open reports' })).toHaveCount(ssr ? 1 : 0)
  } finally {
    await page.close()
  }
})

test('Live accepts only the subscribed field and scroll merges by ID before reset', async ({ page }) => {
  const stream = page.waitForResponse(response => new URL(response.url()).pathname === '/stream')
  await page.goto('/activity')
  await expect(page.getByTestId('live')).toHaveText('delivered server')
  expect((await stream).headers()['content-type']).toContain('text/event-stream')
  await expect(page.getByTestId('cursor')).toHaveText('1')
  const next = page.waitForResponse(response => response.request().headers()['x-inertia-partial-data'])
  await page.getByRole('button', { name: 'Load next' }).click()
  const data = await (await next).json()
  expect((await next).request().headers()['x-socket-id']).toBe('browser-test')
  expect(data.scrollProps.cursor).toMatchObject({ currentPage: 2, pageName: 'batch', reset: false })
  expect(data.props).not.toHaveProperty('revision')
  await expect(page.getByTestId('cursor')).toHaveText('1,2')
  await expect(page.getByTestId('totals')).toHaveText('2')
  await expect(page.getByTestId('live')).toHaveText('delivered server')
  const reset = page.waitForResponse(response => response.request().headers()['x-inertia-reset'])
  await page.getByRole('button', { name: 'Reset' }).click()
  expect((await (await reset).json()).scrollProps.cursor.reset).toBe(true)
  await expect(page.getByTestId('cursor')).toHaveText('1')
  await expect(page.getByTestId('totals')).toHaveText('1')
})

test('DevTools discovery is local to one development session', async ({ page, request }) => {
  const entries = '/_inertia/devtools/entries'
  const document = await page.goto('/?private=do-not-record')
  const id = document.headers()['x-inertia-devtools-id']
  const discovery = page.locator('script[data-inertia-devtools-id]')
  if (!dev) {
    expect(id).toBeUndefined()
    await expect(discovery).toHaveCount(0)
    expect((await page.request.get(entries)).status()).toBe(404)
    return
  }
  expect(id).toBeTruthy()
  expect(JSON.parse(await discovery.textContent())).toBe(id)
  const summary = await page.request.get(entries)
  expect((await summary.json()).map(entry => entry.id)).toContain(id)
  const detail = await page.request.get(entries + '/' + id)
  expect(detail.status()).toBe(200)
  expect((await detail.json()).__meta.component).toBe('Home')
  expect(await detail.text()).not.toContain('do-not-record')
  // Playwright's independent API client shares no cookies with the browser.
  expect((await request.get(entries + '/' + id)).status()).toBe(404)
})

test('private progress isolates sessions, ignores sender echo and rejects revoked subscriptions', async ({ page, request }) => {
  // Observe accepted events before Inertia batches writes to browser history.
  // The final DOM alone cannot prove that the earlier sender echo was ignored.
  await page.addInitScript(() => {
    window.acceptedProgress = []
    document.addEventListener('inertia:live', event => {
      window.acceptedProgress.push(event.detail.payload.__inertia.props)
    })
  })
  const reloads = []
  page.on('request', event => {
    const fields = event.headers()['x-inertia-partial-data']
    if (fields) reloads.push(fields)
  })
  const stream = page.waitForResponse(response => new URL(response.url()).pathname === '/progress')
  await page.goto('/private-activity')
  await expect(page.getByTestId('live')).toHaveText('finished server')
  const own = await stream
  expect(own.status()).toBe(200)
  expect(own.headers()['cache-control']).toContain('no-store')
  const endpoint = own.url()
  await request.get('/private-activity')
  expect((await request.get(endpoint)).status()).toBe(403)
  const replay = await page.request.get(endpoint)
  expect(replay.status()).toBe(200)
  const sent = (await replay.text()).split(/\r?\n/)
    .filter(line => line.startsWith('data: '))
    .map(line => JSON.parse(line.slice(6)).__inertia)
    .filter(Boolean)
  const update = { revision: 'finished', untouched: 'server' }
  expect(sent).toEqual([
    { event: 'changed', socketId: 'browser-test', props: { untouched: 'echo' } },
    { event: 'changed', props: update },
  ])
  expect(await page.evaluate(() => window.acceptedProgress)).toEqual([update])
  expect(reloads).toEqual([])
  const token = (await page.context().cookies()).find(cookie => cookie.name === 'XSRF-TOKEN')
  const revoked = await page.request.post('/revoke', {
    headers: { 'X-XSRF-TOKEN': decodeURIComponent(token.value) },
    maxRedirects: 0,
  })
  expect(revoked.status()).toBe(303)
  expect((await page.request.get(endpoint)).status()).toBe(403)
})
