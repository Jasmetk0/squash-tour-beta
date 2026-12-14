// Real browser actions only. Backend and its private database are owned by the caller.
import assert from 'node:assert/strict'
import {writeFile} from 'node:fs/promises'
import {launch} from './phase6-chrome.mjs'

const [port, run, branch, ...actions] = process.argv.slice(2)
const env = process.env
const light = env.PHASE6_LIGHT === '1'
const started = Number(env.PHASE6_STARTED_MS || Date.now())
const allowed = /^(resolve-live-entry|adopt-saved-draw|next-slot|next-match|confirm-result|transition|season-transition)\+?$/
assert(actions.length && actions.every(action => allowed.test(action)), 'Provide at least one Tour operation')
const id = value => /^[a-zA-Z0-9._-]{1,128}$/.test(value) && !['.', '..'].includes(value)
assert(id(run) && id(branch) && Number.isInteger(Number(port)) && Number(port) >= 1024 && Number(port) <= 65535)
const origin = 'http://127.0.0.1:' + Number(port)
const app = {url: origin + '/admin/runs/' + run + '/tour/editions?gen2=active&branch=' + branch, requests:[]}
const prefix = origin + '/admin/runs/' + run + '/branches/' + branch + '/'
const pending = new Map()
// Observe Chrome's real requests. Never persist URLs, headers, payloads or player IDs.
function measure(method, data) {
  const id = data.requestId
  if (method === 'Network.requestWillBeSent' && data.request.url.startsWith(prefix)) {
    const path = new URL(data.request.url).pathname
    const route = path.includes('/players/') ? 'contributions' : path.split('/').pop()
    if (!/^(active|verified|history|contributions|adoptions|preview|execute|save|[0-9]+)$/.test(route)) return
    const item = {route, start: Math.round(data.wallTime * 1000)}
    pending.set(id, {item, begin:data.timestamp})
    app.requests.push(item)
    return
  }
  const task = pending.get(id)
  if (!task) return
  if (method === 'Network.responseReceived') task.item.status = data.response.status
  if (method !== 'Network.loadingFinished' && method !== 'Network.loadingFailed') return
  const {item, begin} = task
  item.complete = method === 'Network.loadingFinished'
  item.ms = Math.round((data.timestamp - begin) * 1000)
  item.end = item.start + item.ms
  pending.delete(id)
}
const report = {started, light, clock:env.PHASE6_STARTED_MS ? 'server start' : 'driver start',
  actions:[], requests:app.requests, success:false}
const elapsed = () => Date.now() - started
function record(tag, data) {
  console.log('GEN2_BROWSER_' + tag, JSON.stringify(data))
}
function summary(view) {
  return {head:view.head, draft:Number(view.draft), saved:view.saved === 'true',
    season:Number(view.season), week:Number(view.week), closed:Number(view.closed)}
}
async function inspect(page, initial) {
  const count = test => page.evaluate('document.querySelectorAll(' + JSON.stringify(test) + ').length')
  report.players = await count('[data-testid="players"] option')
  report.ranking = await count('[data-testid="ranking"] tbody tr')
  assert(report.players > 0)
  if (env.PHASE6_EXPECT_PLAYERS) assert.equal(report.players, Number(env.PHASE6_EXPECT_PLAYERS))
  if (light) return
  const start = Date.now()
  await page.click('refresh')
  await page.until('repeat active', async () => {
    const view = await page.get('active')
    return view?.snapshot === initial.snapshot && app.requests.filter(x => x.route === 'active' && x.complete).length >= 2
  })
  report.repeat_active_ms = Date.now() - start
  if (Number(initial.closed) > 0) {
    assert(report.ranking > 0, 'Expected a published ranking')
    await page.click('catalog')
    await page.until('history list', () => page.get('edition-0'))
    const begin = Date.now()
    await page.click('edition-0')
    const detail = await page.until('played evidence', () => page.get('edition'))
    report.detail_ms = Date.now() - begin
    report.detail_matches = Number(detail.matches)
    assert(report.detail_matches > 0)
    await page.click('contributions')
    await page.until('player contributions', () => page.get('points'))
  }
}
async function prepare(page, action) {
  await page.click('reason')
  await page.fill('Internal Gen II playability test · ' + action)
  await page.until(action + ' available', () => page.available(action), 12000)
}
async function historyBusy(page) {
  return page.evaluate("fetch('/internal-gen2/history-status', {cache:'no-store', signal:AbortSignal.timeout(10000)})" +
    ".then(r => r.json()).then(data => data.busy)")
}
async function perform(page, index) {
  const action = actions[index].replace(/\+$/, '')
  const before = await page.get('active')
  const item = {action, before:summary(before)}
  report.actions.push(item)
  if (index > 0 || !light) await prepare(page, action)
  if (!light && index === 0) {
    await page.click('verify')
    await page.until('history request', () => app.requests.find(x => x.route === 'verified'))
    if (before.mode === 'parallel' && env.PHASE6_REQUIRE_OVERLAP === '1') {
      await page.until('server-side verification', () => historyBusy(page), 15000)
      item.history_running = true
    }
    if (before.mode === 'serial')
      await page.until('serial verification', async () => (await page.get('history-state'))?.verified === 'true')
  }
  const from = app.requests.length
  const start = Date.now()
  await page.click(action, true)
  const review = await page.until('Preview', () => page.get('review'))
  assert.equal(review.action, action)
  item.preview_ms = Date.now() - start
  if (action === 'resolve-live-entry') {
    item.finals_participants = await page.evaluate('document.querySelectorAll(\'[data-testid="finals-field"] tbody tr\').length')
  }
  const preview = app.requests.slice(from).find(x => x.route === 'preview')
  if (!preview || preview.status !== 200 || !preview.complete)
    throw Error('Missing completed Chrome Preview trace for this action')
  const history = app.requests.find(x => x.route === 'verified')
  item.preview_overlap = !!(history && history.start <= preview.start && (!history.end || history.end > preview.start))
  if (index === 0 && env.PHASE6_REQUIRE_OVERLAP === '1') assert(item.preview_overlap, 'No Preview overlap')
  await page.click('consent')
  const executeStart = Date.now()
  await page.click('execute')
  const draft = await page.until('Execute and refreshed draft', async () => {
    const next = await page.get('active')
    return next && next.snapshot !== before.snapshot && next
  }, 245000)
  item.execute_refresh_ms = Date.now() - executeStart
  const execute = app.requests.slice(from).find(x => x.route === 'execute')
  if (!execute || execute.status !== 201 || !execute.complete)
    throw Error('Missing completed Chrome Execute trace for this action')
  item.execute_overlap = !!(history && history.start <= execute.start && (!history.end || history.end > execute.start))
  item.draft = summary(draft)
  assert.equal(draft.saved, 'false')
  assert.equal(draft.head, before.head)
  assert.equal(Number(draft.draft), Number(before.draft) + 1)
  assert.equal((await page.get('history-state')).verified, 'false')
  assert.equal(await page.get('review'), null)
  if (!actions[index].endsWith('+')) {
    await page.click('save-consent')
    const saving = Date.now()
    await page.click('save')
    const saved = await page.until('Save and refreshed HEAD', async () => {
      const next = await page.get('active')
      return next?.saved === 'true' && next
    }, 245000)
    assert.notEqual(saved.head, draft.head)
    assert.notEqual(saved.snapshot, draft.snapshot)
    assert.equal((await page.get('history-state')).verified, 'false')
    const write = app.requests.slice(from).find(x => x.route === 'save')
    if (!write || write.status !== 201 || !write.complete)
      throw Error('Missing completed Chrome Save trace for this action')
    item.save_refresh_ms = Date.now() - saving
    item.saved = summary(saved)
  }
  record('ACTION', item)
}
async function play(page) {
  record('PID', page.pid)
  await page.navigate(app.url)
  const initial = await page.until('usable Admin', () => page.get('active'))
  await page.rendered()
  report.first_screen_ms = elapsed()
  report.initial = summary(initial)
  report.mode = initial.mode
  if (env.PHASE6_EXPECT_HEAD) assert.equal(initial.head, env.PHASE6_EXPECT_HEAD)
  assert.equal(initial.saved, 'true', 'Start on a clean private Saved copy')
  await prepare(page, actions[0].replace(/\+$/, ''))
  await page.rendered()
  report.first_action_ms = elapsed()
  record('OPEN', {initial:report.initial, screen_ms:report.first_screen_ms, action_ms:report.first_action_ms})
  await inspect(page, initial)
  for (const index of actions.keys()) await perform(page, index)
  const last = await page.get('active')
  report.final = summary(last)
  report.saved_head_revision_id = last.head
  if (!light || env.PHASE6_VERIFY_FINAL === '1') {
    // The superseded response is never installed. Wait for its disposable
    // readers to exit before opening another request with a fresh deadline.
    const queued = Date.now()
    await page.until('reader release', async () => {
      if ((await historyBusy(page)) === false) return true
      await new Promise(resolve => setTimeout(resolve, 450))
      return false
    }, 120000)
    report.previous_read_drain_ms = Date.now() - queued
    const start = Date.now()
    await page.click('verify')
    await page.until('complete history', async () => (await page.get('history-state'))?.verified === 'true')
    assert.equal((await page.get('active')).snapshot, last.snapshot)
    report.final_history_ms = Date.now() - start
  }
  report.success = true
}

let page
try {
  page = await launch(measure)
  await play(page)
} finally {
  if (page) await page.close()
  report.elapsed_ms = elapsed()
  record('REPORT', report)
  if (env.PHASE6_REPORT) await writeFile(env.PHASE6_REPORT, JSON.stringify(report) + '\n', {mode:0o600})
}
