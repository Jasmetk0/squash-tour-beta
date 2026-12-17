import assert from 'node:assert/strict'
import {launch} from './phase6-chrome.mjs'

const [origin, run, branch, phase] = process.argv.slice(2)
assert.match(origin ?? '', /^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
assert.match(run ?? '', /^run-[a-f0-9]+$/)
assert.match(branch ?? '', /^branch-[a-f0-9]+$/)
assert(['edit', 'reopen'].includes(phase))
const writes = []
const browser = await launch((kind, data) => {
  if (kind === 'Network.requestWillBeSent' && data.request.method === 'POST') writes.push(new URL(data.request.url).pathname)
})
try {
  const expr = (code, ...args) => browser.evaluate('(' + code.toString() + ')(' + args.map(x => JSON.stringify(x)).join(',') + ')')
  const expectText = value => browser.until(value, () => expr(value => {
    const panel = [...document.querySelectorAll('h3')].find(x => x.textContent === 'Internal Edition Drafts')?.closest('article')
    const error = panel?.querySelector('[role=alert]')?.textContent
    if (error) return {error}
    return document.body?.innerText.includes(value) ? {matched:true} : false
  }, value), 20000).then(result => {if (result.error) throw Error(result.error)})
  const click = value => browser.until(value, () => expr(value => {
    const item = [...document.querySelectorAll('button')].find(e => e.textContent.trim() === value)
    if (!item || item.matches(':disabled') || !item.checkVisibility()) return false
    item.click()
    return true
  }, value), 20000)
  async function fill(label, value) {
    await browser.until(label, () => expr(label => {
      const field = [...document.querySelectorAll('label')].find(l => l.textContent.trim() === label)?.control
      if (!field || field.disabled || !field.checkVisibility()) return false
      field.focus(); field.select(); return true
    }, label), 20000)
    await browser.fill(value)
  }
  async function visit(suffix = '') {
    const destination = `/admin/gen2/${run}/${branch}${suffix}`
    await browser.navigate(origin + destination)
    await browser.until('same-origin Admin', () => expr((url,path) =>
      location.origin === url && location.pathname + location.search === path &&
      document.readyState === 'complete', origin, destination), 20000)
  }
  await visit('?managed_draft_browser_setup=1')
  await browser.until('mounted internal draft panel', () => expr(() =>
    [...document.querySelectorAll('h3')].some(element =>
      ['Internal Edition Drafts','Interní koncepty turnajů'].includes(element.textContent.trim()))), 20000)
  await browser.rendered()
  await expr(() => localStorage.setItem('squash-engine-language-v1', 'en'))
  await visit()
  await click('Open internal Edition Drafts')
  if (phase === 'edit') {
    await expectText('Saved internal drafts: 0. Working: 0.')
    await fill('Draft identifier', 'synthetic-browser-unknown')
    await fill('Draft name', 'Incomplete tournament')
    await fill('Qualification slots (comma separated)', '1,2')
    await click('Review internal draft')
    await expectText('Required input · week')
    await expectText('Unresolved dependency · source_package_id')
    await expectText('Optional unknown value · prize_money_table')
    assert.deepEqual(writes.map(path=>path.split('/').at(-1)), ['preview'])
    await click('Confirm internal draft')
    await expectText('Saved internal drafts: 0. Working: 1.')
    await click('Save internal draft')
    await expectText('Saved internal drafts: 1. Working: 1.')
    assert.deepEqual(writes.map(path=>path.split('/').at(-1)), ['preview','execute','save'])
  } else {
    await expectText('Saved internal drafts: 1. Working: 1.')
    await expectText('Incomplete tournament')
    await expectText('Unresolved dependency · source_package_id')
    assert.deepEqual(writes, [])
  }
  console.log(JSON.stringify({writes:writes.length}))
} finally {
  await browser.close()
}
