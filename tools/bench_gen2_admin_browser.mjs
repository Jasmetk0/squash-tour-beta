// Cold navigation to the saved W10 fixture of tour-entry-portfolio-create.
// Observe the live Admin and its network without delaying or replacing fetch.
import assert from 'node:assert/strict'
import {launch} from '../web/scripts/phase6-chrome.mjs'

const [origin, run, branch, head] = process.argv.slice(2)
assert.match(origin ?? '', /^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
for (const value of [run, branch, head]) assert.match(value ?? '', /^[A-Za-z0-9._-]{1,128}$/)
const tour = `/admin/gen2/runs/${run}/branches/${branch}/calendar-tour`
const writes = []
const statuses = new Map()
const browser = await launch((kind, data) => {
  if (kind === 'Network.requestWillBeSent' && data.request.method === 'POST') writes.push(data.request.url)
  if (kind === 'Network.responseReceived') statuses.set(new URL(data.response.url).pathname, data.response.status)
})
try {
  await browser.beforeDocument(`localStorage.setItem('squash-engine-language-v1', 'en')`)
  await browser.navigate(`${origin}/admin/gen2/${run}/${branch}`)
  await browser.until('Saved portfolio, ranking and enabled next command', () => browser.evaluate(`(() => {
    const text = document.body?.innerText
    return text?.includes(${JSON.stringify(head)}) && text.includes('S1 · W10 · Saved') &&
      text.includes('Saved ranking') && !text.includes('Verifying history and available actions…') &&
      [...document.querySelectorAll('button')].some(el => !el.disabled && el.checkVisibility() &&
        el.textContent.includes('Review: Advance week'))
  })()`), 20000)
  await browser.rendered()
  const timing = await browser.evaluate(`(() => {
    const resource = suffix => performance.getEntriesByName(location.origin + ${JSON.stringify(tour)} + suffix)
      .map(r => [r.startTime, r.responseEnd, r.decodedBodySize])
    return {ready_ms: performance.now(), opening: resource('/opening-status'), full: resource('')}
  })()`)
  assert.equal(statuses.get(tour + '/opening-status'), 200)
  assert.equal(statuses.get(tour), 200)
  assert.deepEqual(writes, [])
  assert(timing.full.length && timing.full.every(([, end, bytes]) => bytes > 0 && end <= timing.ready_ms))
  console.log(JSON.stringify({...timing, head, writes: writes.length}))
} finally {
  await browser.close()
}
