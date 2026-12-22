import { expect, test } from '@playwright/test'

test.setTimeout(60000)

async function post(client, url, headers = {}) {
  const token = (await client.page.context().cookies()).find(cookie => cookie.name === 'XSRF-TOKEN')
  return client.page.request.post(client.origin + url, {
    maxRedirects: 0,
    headers: { 'X-XSRF-TOKEN': decodeURIComponent(token.value), ...headers },
  })
}

async function open(client, organization) {
  const joined = await post(client, '/enter')
  expect(joined.status()).toBe(200)
  const seat = await joined.json()
  expect(seat.organization).toBe(organization)
  client.worker = seat.worker
  const stream = client.page.waitForResponse(event => new URL(event.url()).pathname === '/progress')
  await client.page.goto(client.origin + '/board')
  await expect(client.page.getByRole('heading')).toHaveText(organization)
  const response = await stream
  expect(response.status()).toBe(200)
  expect(response.headers()['content-type']).toContain('text/event-stream')
  client.room = new URL(response.url()).searchParams.get('room')
}

async function connect(browser, origin, organization) {
  const page = await browser.newPage()
  const client = { page, origin, requests: 0, reloads: [], errors: [] }
  page.on('pageerror', error => client.errors.push(error.name))
  page.on('request', request => {
    const path = new URL(request.url()).pathname
    if (path === '/progress') client.requests++
    const partial = request.headers()['x-inertia-partial-data']
    if (partial) client.reloads.push(partial)
  })
  await page.addInitScript(() => {
    window.accepted = 0
    document.addEventListener('inertia:live', () => window.accepted++)
  })
  expect((await page.request.get(origin + '/')).status()).toBe(200)
  await open(client, organization)
  return client
}

async function subscribers(client, count) {
  await expect.poll(async () => {
    const reply = await client.page.request.get(client.origin + '/status')
    return (await reply.json()).subscribers
  }).toBe(count)
}

function current(client) {
  return client.page.getByTestId('revision')
}

function accepted(client) {
  return client.page.evaluate(() => window.accepted)
}

test('two workers authorize membership, refresh after loss and revoke old streams', async ({ browser, baseURL }) => {
  const other = new URL(baseURL)
  other.port = String(Number(other.port) + 1)
  const sender = await connect(browser, baseURL, 'North')
  const peer = await connect(browser, other.origin, 'North')
  const outsider = await connect(browser, baseURL, 'South')
  try {
    expect(sender.worker).not.toBe(peer.worker)
    expect(peer.room).toBe(sender.room)
    expect(outsider.room).not.toBe(sender.room)
    await subscribers(sender, 2)
    await subscribers(outsider, 1)

    const room = '?room=' + sender.room
    const foreign = outsider.page.request
    expect((await foreign.get(baseURL + '/progress' + room)).status()).toBe(403)
    expect((await foreign.get(baseURL + '/board' + room)).status()).toBe(403)
    expect((await post(outsider, '/publish' + room)).status()).toBe(403)
    expect((await foreign.post(baseURL + '/publish')).status()).toBe(419)

    // The publisher derives the sender from the session, even with a forged hint.
    const sent = await post(sender, '/publish', { 'X-Socket-Id': 'untrusted' })
    expect(await sent.json()).toEqual({ worker: sender.worker, revision: 1 })
    await expect(current(peer)).toHaveText('1')
    expect(await accepted(peer)).toBe(1)
    expect(peer.reloads).toEqual([])

    const burst = await post(sender, '/publish?action=burst')
    expect((await burst.json()).revision).toBe(13)
    await expect(current(peer)).toHaveText('13')
    await expect.poll(() => accepted(peer)).toBe(13)
    expect(peer.reloads.length).toBeGreaterThan(0)
    expect(peer.reloads.length).toBeLessThan(12)
    expect(peer.reloads.every(name => name === 'revision')).toBe(true)

    // End the actual SSE response without sending the new value. The official
    // client must fetch the authoritative state after EventSource reconnects.
    const before = peer.reloads.length
    expect((await post(peer, '/publish?action=interrupt')).status()).toBe(204)
    await expect.poll(() => peer.requests).toBe(2)
    await expect(current(peer)).toHaveText('14')
    expect(peer.reloads.length).toBeGreaterThan(before)
    await subscribers(sender, 2)
    expect(await accepted(sender)).toBe(0)
    expect(await accepted(outsider)).toBe(0)
    await expect(current(outsider)).toHaveText('0')

    // Revoke the peer through the other worker while its stream is open.
    const throughFirst = { ...peer, origin: baseURL }
    expect((await post(throughFirst, '/publish?action=leave')).status()).toBe(204)
    await subscribers(sender, 1)
    expect((await peer.page.request.get(peer.origin + '/progress' + room)).status()).toBe(403)
    expect((await peer.page.request.get(peer.origin + '/board')).status()).toBe(403)
    expect((await post(peer, '/publish')).status()).toBe(403)

    await open(peer, 'South')
    await subscribers(outsider, 2)
    expect((await post(sender, '/publish')).status()).toBe(200)
    expect((await post(outsider, '/publish')).status()).toBe(200)
    await expect(current(peer)).toHaveText('1')
    expect(await accepted(peer)).toBe(1)
    expect((await peer.page.request.get(peer.origin + '/progress' + room)).status()).toBe(403)

    await peer.page.getByRole('link', { name: 'Leave board' }).click()
    await subscribers(outsider, 1)
    for (const client of [sender, peer, outsider]) expect(client.errors).toEqual([])
    console.log(JSON.stringify({ invalidations: 12, partialReloads: before, opens: peer.requests }))
  } finally {
    await Promise.all([sender, peer, outsider].map(client => client.page.close()))
  }
})
