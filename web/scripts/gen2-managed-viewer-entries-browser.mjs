import assert from 'node:assert/strict'
import {launch} from './phase6-chrome.mjs'

const [origin, run, historic, latest] = process.argv.slice(2)
assert.match(origin ?? '', /^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
for (const value of [run,historic,latest]) assert.match(value ?? '', /^[A-Za-z0-9_-]{1,128}$/)
const requests = []
const browser = await launch((kind, data) => {
  if (kind === 'Network.requestWillBeSent' && data.request.url.startsWith(origin + '/')) {
    requests.push({path:new URL(data.request.url).pathname,method:data.request.method})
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
  const viewer = `/viewer/gen2/runs/${run}`
  await browser.navigate(origin + '/admin/gen2')
  await browser.rendered()
  await expr(() => localStorage.setItem('squash-engine-language-v1', 'en'))
  await browser.navigate(origin + '/admin/gen2')
  await click('Published entries (Browser generated tour)')
  await visible('Gen II Viewer: entries')
  await visible(latest)
  await visible('Generated native portfolio B')
  await click('Generated native portfolio A')
  await visible('Editions in this revision')
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), latest)
  await click('Edition scores')
  await visible('No confirmed results in this revision.')
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), latest)
  await click('Entries in this revision')
  await click('Editions in this revision')
  await visible('Generated native portfolio B')
  await browser.navigate(`${origin}${viewer}?revision_id=${historic}`)
  await visible(historic)
  await visible('Generated native portfolio A')
  assert.equal(await expr(() => document.body.innerText.includes('Generated native portfolio B')), false)
  await click('Generated native portfolio A')
  await visible('Provisional')
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), historic)
  await click('Entry history')
  await visible('Published Entry history')
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), historic)
  assert.equal(await expr(() => document.body.innerText.includes('S1 W5 · slot 2')), false)
  await click('Latest Saved overview')
  await visible('S1 W5 · slot 2')
  await click('S1 W3 · slot 1')
  await visible('Provisional')
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), historic)
  assert.ok(requests.some(r => r.path === viewer + '/entry-history'))
  await click('Official ranking')
  await visible('S1 W3')
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), historic)
  await click('Latest Saved overview')
  await visible('S1 W9')
  await click('Published entries')
  await visible('Generated native portfolio B')
  await browser.navigate(`${origin}${viewer}?revision_id=unknown-saved-id`)
  await visible('The Saved Entry view is unavailable.')
  assert.equal(await expr(() => document.body.innerText.includes('Provisional')), false)
  assert.ok(requests.some(r => r.path === viewer + '/entries'))
  assert.ok(requests.some(r => r.path === viewer + '/edition-scores'))
  assert.ok(requests.every(r => r.method === 'GET'))
  console.log(JSON.stringify({latest,historic,writes:0}))
} finally {
  await browser.close()
}
