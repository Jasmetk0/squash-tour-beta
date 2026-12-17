import assert from 'node:assert/strict'
import {launch} from './phase6-chrome.mjs'

const [origin, run, branch, physicalSlot] = process.argv.slice(2)
assert.match(origin ?? '', /^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
assert.match(physicalSlot ?? '', /^[1-9][0-9]*$/)
const path = '/admin/gen2/' + encodeURIComponent(run) + '/' + encodeURIComponent(branch)
const writes = [], reads = []
const browser = await launch((kind, data) => {
  if (kind !== 'Network.requestWillBeSent' || !data.request.url.startsWith(origin + '/')) return
  const url = new URL(data.request.url)
  if (data.request.method !== 'GET') writes.push(url.pathname)
  if (url.pathname.endsWith('/calendar-tour/post-draw-withdrawal-review')) reads.push(url)
})
try {
  const expr = (code, ...args) => browser.evaluate('(' + code.toString() + ')(' + args.map(x => JSON.stringify(x)).join(',') + ')')
  const has = (text) => expr(text => document.body?.innerText.includes(text),text)
  const panel = 'Post-draw withdrawal review (read only)'
  await browser.navigate(origin + path)
  await browser.rendered()
  await expr(() => localStorage.setItem('squash-engine-language-v1', 'en'))
  await browser.navigate(origin + path + '?language=en')
  await browser.until(panel, () => has(panel), 30000)

  const choose = (label, value) => browser.until(label, () => expr((label,value) => {
    const field = [...document.querySelectorAll('label')].find(row => row.firstChild?.textContent.trim() === label)?.control
    if (!field || field.disabled || ![...field.options].some(option => option.value === value)) return false
    field.value = value
    field.dispatchEvent(new Event('change', {bubbles:true}))
    return true
  }, label,value), 10000)
  const read = () => browser.until('read', () => expr(() => {
    const button = [...document.querySelectorAll('button')].find(row => row.textContent.trim() === 'Read verified slot status')
    if (!button || button.disabled) return false
    button.click()
    return true
  }), 10000)

  await choose('Main Draw slot',physicalSlot)
  await read()
  await browser.until('qualification order', () => has('Verified Qualification loser order'), 30000)
  assert.equal(await expr(heading => {
    const panel = [...document.querySelectorAll('legend')].find(row => row.textContent.trim() === heading)?.parentElement
    return panel?.querySelectorAll('ol li').length
  },panel), 3)
  assert(await has('Replacement eligibility, availability, and Draw freeze are not verified.'))
  assert.equal(reads.length, 1)
  assert.equal(reads[0].searchParams.get('edition_id'), 'synthetic-portfolio-a')
  assert.equal(reads[0].searchParams.get('physical_slot_index'), physicalSlot)
  assert.match(reads[0].searchParams.get('expected_draw_fingerprint') ?? '', /^[0-9a-f]{64}$/)
  assert(reads[0].searchParams.get('expected_revision_id'))
  await choose('Selected Edition','synthetic-portfolio-b')
  await browser.until('old order cleared', async () => !(await has('Verified Qualification loser order')), 10000)
  assert.equal(reads.length, 1) // selection alone never asks the server
  assert.deepEqual(writes, [])
} finally {
  await browser.close()
}
