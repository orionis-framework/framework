import { join } from 'node:path'
import { chromium, expect, test } from '@playwright/test'

test('Official Inertia 0.9.0 extension inspects real Orionis visits', async ({ baseURL, request }) => {
  const extension = join(process.env.LAB, 'extension')
  const context = await chromium.launchPersistentContext(join(process.env.LAB, 'profile'), {
    channel: 'chromium',
    headless: true,
    args: [
      '--disable-extensions-except=' + extension,
      '--load-extension=' + extension,
      '--auto-open-devtools-for-tabs',
      '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
    ],
  })
  try {
    const page = context.pages()[0] || await context.newPage()
    const worker = context.serviceWorkers()[0] ?? await context.waitForEvent('serviceworker')
    expect(await worker.evaluate(() => chrome.runtime.getManifest().version)).toBe('0.9.0')
    const discovery = await page.goto(baseURL + '/?q=synthetic-marker')
    await expect(page.getByRole('link', { name: 'Open reports' })).toBeVisible()
    const initialId = discovery.headers()['x-inertia-devtools-id']
    expect(Boolean(initialId)).toBe(true)
    const tabId = await worker.evaluate(async origin => {
      const [tab] = await chrome.tabs.query({ url: origin + '/*' })
      return tab?.id
    }, baseURL)
    expect(typeof tabId).toBe('number')
    await expect.poll(async () => worker.evaluate(async () =>
      (await chrome.storage.session.get('devtoolsTabId')).devtoolsTabId,
    )).toBe(tabId)
    // Open the untouched extension panel as a separate tab at the same URL
    // registered by devtools.html, bound to the real inspected tab.
    const panel = await context.newPage()
    await panel.goto(new URL('/panel/panel.html?tabId=' + tabId, worker.url()).href)
    await page.bringToFront()
    const entries = baseURL + '/_inertia/devtools/entries'
    const option = id => panel.locator('#timeline-option-' + id)
    const read = async id => {
      const result = await page.request.get(entries + '/' + id)
      expect(result.status()).toBe(200)
      const data = await result.json()
      expect(data.http.requestHeaders).toEqual({})
      expect(data.http.responseHeaders).toEqual({})
      expect(data.http.requestBody.status).toBe('omitted')
      expect(data.http.responseBody.status).toBe('omitted')
      expect(JSON.stringify(data).includes('synthetic-marker')).toBe(false)
      return data.__meta
    }
    const find = async kind => {
      const rows = await (await page.request.get(entries)).json()
      return rows.find(item => item.requestType === kind)?.id
    }
    await expect(option(initialId)).toBeVisible()
    expect((await read(initialId)).requestType).toBe('initial')
    expect((await request.get(entries + '/' + initialId)).status()).toBe(404)
    await page.getByRole('link', { name: 'Open reports' }).click()
    await expect(page.getByText('Enter a title with 3 to 80 characters.')).toBeVisible()
    const root = await find('navigate')
    const deferred = await find('deferred')
    await expect(option(root)).toBeVisible()
    await expect(option(deferred)).toBeVisible()
    const meta = await read(root)
    expect(meta.batchId).toBe(root)
    expect(meta.component).toBe('Reports')
    expect(Boolean(meta.tabUuid && meta.visitId)).toBe(true)
    expect((await read(deferred)).batchId).toBe(root)
    await option(deferred).click()
    await panel.getByRole('tab', { name: 'Route' }).click()
    await expect(panel.getByText('/reports', { exact: true }).last()).toBeVisible()
    await expect(panel.getByText('Reports', { exact: true }).last()).toBeVisible()
    await panel.getByRole('tab', { name: 'Props' }).click()
    await expect(panel.getByText('hint', { exact: true }).first()).toBeVisible()
    await page.bringToFront()
    for (const kind of ['partial', 'poll', 'prefetch']) {
      await page.evaluate(async kind => {
        const url = performance.getEntriesByType('resource')
          .find(row => new URL(row.name).pathname.endsWith('/@inertiajs_vue3.js')).name
        const { router } = await import(url)
        if (kind === 'partial') router.reload({ only: ['hint'] })
        if (kind === 'poll') {
          const poll = router.poll(500, {
            only: ['hint'],
            onFinish: () => poll.stop(),
          }, { keepAlive: true })
        }
        if (kind === 'prefetch') router.prefetch('/?probe=synthetic-marker')
      }, kind)
      await expect.poll(() => find(kind)).toBeTruthy()
      const id = await find(kind)
      await expect(option(id)).toBeVisible()
      const item = await read(id)
      expect(item.tabUuid).toBe(meta.tabUuid)
      expect(item.batchId).toBe(kind === 'prefetch' ? id : root)
      expect(Boolean(item.visitId)).toBe(true)
      expect(item.visitId === meta.visitId).toBe(false)
      expect((await request.get(entries + '/' + id)).status()).toBe(404)
    }
    const recorded = await (await page.request.get(entries)).json()
    expect(recorded.map(item => item.requestType).sort()).toEqual(
      ['deferred', 'initial', 'navigate', 'partial', 'poll', 'prefetch'],
    )
    console.log('Inertia DevTools 0.9.0, Chromium ' + context.browser().version())
  } finally {
    await context.close()
  }
})
