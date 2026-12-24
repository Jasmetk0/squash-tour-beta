// Actual local Admin bundle and network; hold delivery of only the full HTTP
// response so a slow machine or warm fixture cannot hide the first paint.
import assert from 'node:assert/strict'
import {launch} from './phase6-chrome.mjs'

const [origin,run,branch,head] = process.argv.slice(2)
assert.match(origin ?? '', /^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
for (const value of [run,branch,head]) assert.match(value ?? '', /^[A-Za-z0-9._-]{1,128}$/)
const root = `/admin/gen2/runs/${run}/branches/${branch}/calendar-tour`
const writes = []
const actualResponses = new Map()
const browser = await launch((kind, data) => {
  if (kind === 'Network.requestWillBeSent' && data.request.method === 'POST') writes.push(data.request.url)
  if (kind === 'Network.responseReceived') actualResponses.set(new URL(data.response.url).pathname, data.response.status)
})
try {
  await browser.beforeDocument(`(() => {
    localStorage.setItem('squash-engine-language-v1', 'en')
    const nativeFetch = window.fetch
    const gate = new Promise(resolve => { window.releaseOpeningBrowserTest = resolve })
    window.fetch = (...args) => {
      const uri = new URL(String(args[0]), window.location.origin)
      const pending = nativeFetch(...args)
      return uri.pathname === ${JSON.stringify(root)} && args[1]?.method === 'GET'
        ? Promise.all([pending, gate]).then(([actual]) => actual) : pending
    }
  })()`)
  await browser.navigate(`${origin}/admin/gen2/${run}/${branch}`)
  await browser.until('verified position before command availability', () => browser.evaluate(`(() => {
    if (!document.body?.innerText.includes('Verifying history and available actions…')) return false
    return document.body.innerText.includes(${JSON.stringify(head)})
      && ![...document.querySelectorAll('button')].some(button => button.textContent.includes('Review: Advance week'))
  })()`), 20000)
  assert.equal(actualResponses.get(root + '/opening-status'), 200)
  await browser.evaluate('window.releaseOpeningBrowserTest()')
  await browser.until('full authenticated Managed Admin controls', () => browser.evaluate(`(() =>
    !document.body.innerText.includes('Verifying history and available actions…') &&
    [...document.querySelectorAll('button')].some(button => button.textContent.includes('Review: Advance week')) &&
    document.body.innerText.includes(${JSON.stringify(head)})
  )()`), 20000)
  assert.equal(actualResponses.get(root), 200)
  assert.deepEqual(writes, [])
  console.log(JSON.stringify({opening:200,full:200,writes:0,head}))
} finally {
  await browser.close()
}
