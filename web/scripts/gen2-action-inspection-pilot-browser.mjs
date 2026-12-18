// Actual local Managed browser check. Never submits a sporting action.
import assert from 'node:assert/strict'
import {launch} from './phase6-chrome.mjs'

const [origin, run, branch] = process.argv.slice(2)
assert.match(origin ?? '', /^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
for (const id of [run, branch]) assert.match(id ?? '', /^[a-zA-Z0-9_-]{1,128}$/)
const career = `/admin/gen2/${run}/${branch}`
const full = `/admin/gen2/runs/${run}/branches/${branch}/calendar-tour`
const compact = full + '/action-inspection'
const reads = {full:0, compact:0}
let requestsThatCouldWrite = 0
const browser = await launch((kind, {request} = {}) => {
  if (kind !== 'Network.requestWillBeSent' || !request?.url.startsWith(origin + '/')) return
  if (request.method !== 'GET') requestsThatCouldWrite += 1
  const target = new URL(request.url)
  if (target.pathname === full) reads.full += 1
  if (target.pathname === compact) {
    assert.equal(target.search, '')
    reads.compact += 1
  }
})
try {
  const expr = (code, ...args) => browser.evaluate('(' + code.toString() + ')(' + args.map(x => JSON.stringify(x)).join(',') + ')')
  const text = value => browser.until(value, () => expr(value => document.body?.innerText.includes(value), value), 20000)
  const path = suffix => origin + career + suffix
  const assertMode = () => expr(() => document.body.innerText.includes('Read-only inspection')
    && document.body.innerText.includes('Current ranking') && document.body.innerText.includes('Next slot 3')
    && ![...document.querySelectorAll('button')].some(button => /Preview|Review:|Save tournament|Execute/.test(button.textContent)))
  await browser.navigate(origin + '/health')
  await browser.until('local origin', () => expr(value => location.origin === value, origin), 20000)
  await expr(() => localStorage.setItem('squash-engine-language-v1', 'en'))
  await browser.navigate(path('?inspection=read-only-v1'))
  await browser.until('scoped read-only view', assertMode, 20000)
  assert.deepEqual(reads, {full:0,compact:1})
  await browser.until('click read-only reload', () => expr(() => {
    const button = [...document.querySelectorAll('button')].find(el => el.textContent?.trim() === 'Reload read-only view')
    if (!button || button.disabled) return false
    button.click()
    return true
  }), 20000)
  await browser.until('read-only view reloaded', async () => reads.compact === 2 && await assertMode(), 20000)
  assert.deepEqual(reads, {full:0,compact:2})

  await browser.until('explicit full controls link', () => expr(path => {
    const a = [...document.querySelectorAll('a')].find(el => el.textContent?.trim() === 'Open full controls')
    if (!a || a.getAttribute('href') !== path) return false
    a.click()
    return true
  }, career), 20000)
  await browser.until('standard path after explicit selection', () => expr(path =>
    location.pathname === path && location.search === '', career), 20000)
  await browser.until('standard position read', () => reads.full === 1, 20000)
  await text('Next slot 3')
  assert.equal(await expr(() => document.body.innerText.includes('Read-only inspection')), false)
  assert.deepEqual(reads, {full:1,compact:2})

  await browser.navigate(path('?inspection=read-only-v1&inspection=read-only-v1'))
  await text('Invalid or ambiguous inspection mode')
  assert.deepEqual(reads, {full:1,compact:2})
  assert.equal(requestsThatCouldWrite, 0)
  console.log(JSON.stringify({compact:reads.compact, explicitFull:reads.full, writes:0, invalidModeDenied:true}))
} finally { await browser.close() }
