// Real Chrome only; the caller owns the isolated database and the capability.
import assert from 'node:assert/strict'
import {launch} from './phase6-chrome.mjs'

const [port, run, branch, mode] = process.argv.slice(2)
const capability = process.env.SQUASH_NATIVE_FORK_ADMIN_CAPABILITY
const identity = value => /^[A-Za-z0-9._-]{1,128}$/.test(value) && !['.', '..'].includes(value)
assert(identity(run) && identity(branch) && Number.isInteger(Number(port)) && Number(port) >= 1024 && Number(port) <= 65535)
assert(/^[a-f0-9]{64}$/.test(capability ?? '') && ['play', 'read'].includes(mode))
const origin = 'http://127.0.0.1:' + Number(port)
const prefix = origin + '/admin/runs/' + run + '/branches/' + branch + '/calendar-tour/native-fork'
let command
const writes = []
const page = await launch((method, event) => {
  // Do not retain or print network headers, URLs or the capability.
  if (method !== 'Network.requestWillBeSent' || event.request.method !== 'POST') return
  const path = event.request.url
  if (path === prefix + '/preview') command = JSON.parse(event.request.postData)
  if (path.startsWith(prefix + '/')) writes.push(path.slice(prefix.length))
})
const element = id => 'document.querySelector(' + JSON.stringify('[data-testid="' + id + '"]') + ')'
async function waitFor(id, condition = () => true) {
  return page.until(id, async () => {
    const error = await page.evaluate('document.querySelector("[role=alert]")?.textContent')
    if (error) throw Error('Native browser rejected ' + id + ' (' + (error.match(/HTTP \d+/)?.[0] ?? 'validation') + ')')
    const data = await page.get(id)
    return data && condition(data) ? data : null
  })
}
async function fill(id, value) {
  await page.until(id, () => page.evaluate('!!' + element(id)))
  await page.evaluate(element(id) + '.focus()')
  await page.fill(value)
}
try {
  await page.navigate(origin + '/internal-gen2/native-fork?run=' + encodeURIComponent(run) + '&branch=' + encodeURIComponent(branch))
  await fill('native-capability', capability)
  await page.click('native-connect')
  const before = await waitFor('native-current', state => state.saved === 'true')
  assert(await page.evaluate('localStorage.length===0 && sessionStorage.length===0 && document.cookie===""'))
  assert(await page.evaluate('!document.querySelector("[data-testid=native-capability]")'))
  let after = before
  if (mode === 'play') {
    await fill('native-reason', 'Browser native fork next match')
    await page.click('next-match', true)
    await waitFor('native-preview')
    assert(await page.evaluate(element('native-execute') + '.disabled'))
    await page.click('native-consent')
    await page.click('native-execute')
    const dirty = await waitFor('native-current', state => state.saved === 'false' && state.snapshot !== before.snapshot)
    assert.equal(dirty.head, before.head)
    assert(await page.evaluate(element('native-save') + '.disabled'))
    await page.click('native-save-consent')
    await page.click('native-save')
    after = await waitFor('native-current', state => state.saved === 'true' && state.head !== before.head)
    assert.deepEqual(writes, ['/preview', '/execute', '/save'])
    assert(command?.action === 'next-match')
  } else assert.deepEqual(writes, [])
  // Inspect a real Saved career, not the dirty player state.
  await page.evaluate('(() => {const e=' + element('native-player') + ';e.selectedIndex=1;e.dispatchEvent(new Event("change",{bubbles:true}));})()')
  await page.click('native-career-read')
  await waitFor('native-career')
  assert(await page.evaluate('localStorage.length===0 && sessionStorage.length===0 && document.cookie===""'))
  const report = {mode, before:before.head, after:after.head, snapshot:after.snapshot, command:command ?? null}
  // The fixture uses generated players. Only command and identity evidence, never credentials.
  console.log('GEN2_NATIVE_FORK_BROWSER_PASS ' + JSON.stringify(report))
} finally {
  await page.close()
}
