import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {launch} from './phase6-chrome.mjs'

const [active, restarted, run, anchor, opening] = process.argv.slice(2)
for (const origin of [active,restarted]) assert.match(origin ?? '', /^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
for (const value of [run,anchor,opening]) assert.match(value ?? '', /^[A-Za-z0-9_-]{1,128}$/)
assert.notEqual(active,restarted)
const origins = new Set([active,restarted])
const manifestText = await readFile(new URL('../dist/.vite/manifest.json', import.meta.url),'utf8').catch(error => {
  if (error.code !== 'ENOENT') throw error
  return null
})
const manifest = manifestText === null ? null : JSON.parse(manifestText)
const path = `/viewer/gen2/runs/${run}`
const query = `?view=ranking-history&revision_id=${anchor}`
const requests = new Map(), extra = new Map(), received = new Map()
const browser = await launch((kind, data) => {
  if (kind === 'Network.requestWillBeSent' && origins.has(new URL(data.request.url).origin)) {
    requests.set(data.requestId, data.request)
  } else if (kind === 'Network.requestWillBeSentExtraInfo') {
    extra.set(data.requestId, data.headers)
  } else if (kind === 'Network.responseReceived') {
    received.set(data.requestId, data.response.status)
  }
})
try {
  const expr = (code, ...args) => browser.evaluate('(' + code.toString() + ')(' + args.map(x => JSON.stringify(x)).join(',') + ')')
  const visible = value => browser.until(value, () => expr(value => document.body?.innerText.includes(value), value), 20000)
  const click = value => browser.until(value, () => expr(value => {
    const link = [...document.querySelectorAll('a')].find(item => item.textContent.trim() === value)
    if (!link || !link.checkVisibility()) return false
    link.click()
    return true
  }, value), 20000)
  const scanHeader = raw => Object.entries(raw ?? {}).find(([name]) => name.toLowerCase() === 'x-gen2-viewer-scan')?.[1]
  const observed = (origin, ticket, status) => [...requests].some(([requestId,req]) => {
    const url = new URL(req.url)
    const header = scanHeader(extra.get(requestId)) ?? scanHeader(req.headers) ?? null
    return url.origin === origin && url.pathname === path + '/ranking-history'
      && req.method === 'GET' && url.searchParams.get('revision_id') === anchor
      && [...url.searchParams.keys()].join() === 'revision_id' && !url.hash
      && header === ticket && received.get(requestId) === status
  })

  await browser.navigate(active + path + query)
  await click('Pokračovat v ověřování historie')
  await visible('S1 W1')
  const fragment = await expr(() => location.hash)
  assert.ok(/^#scan=[A-Za-z0-9_-]{32}$/.test(fragment), 'Opaque ticket is missing from the browser fragment')
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), anchor)
  const ticket = fragment.slice(6)
  await browser.until('exact anchor header-only GET', () => observed(active,ticket,200), 5000)
  await click('S1 W1')
  await visible('S1 W1')
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), opening)
  assert.equal(await expr(() => location.hash), '')

  // A brand new app process with the same signed store cannot recognize the
  // old opaque ticket. It must offer a new start at the surviving revision.
  await browser.navigate(restarted + path + query + fragment)
  await visible('V procházení historie už nelze pokračovat.')
  await browser.until('expired header ticket returns 410', () => observed(restarted,ticket,410), 5000)
  await click('Začít znovu od uložené revize')
  await visible('Pokračovat v ověřování historie')
  assert.equal(await expr(() => location.hash), '')
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), anchor)
  await browser.until('restart GET without stale header', () => observed(restarted,null,200), 5000)
  assert.ok([...requests.values()].every(request => request.method === 'GET'))
  if (manifest) {
    const files = new Set([...requests.values()].map(request => new URL(request.url).pathname))
    const stock = manifest['src/App.tsx']?.file
    const viewer = manifest['src/pages/gen2/ManagedViewerEntries.tsx']?.file
    assert.ok(stock && viewer && stock !== viewer, 'Expected distinct lazy entry files in the manifest')
    assert.ok(files.has('/' + viewer), 'Direct Viewer did not request its verified bundle')
    assert.ok(!files.has('/' + stock), 'Direct Viewer unexpectedly requested the stock App')
  }
  console.log(JSON.stringify({canonicalOlder:true,restart:true,writes:0}))
} finally {
  await browser.close()
}
