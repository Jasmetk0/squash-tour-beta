// Measure browser fetch/body/parse on one already-open, loopback synthetic Run.
// Not a normal Managed UI journey, and it never arms or submits a command.
import assert from 'node:assert/strict'
import {launch} from './phase6-chrome.mjs'

const [origin, run, branch, head, checkpoint, tournament] = process.argv.slice(2)
assert.match(origin ?? '', /^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
for (const id of [run, branch, head]) assert.match(id ?? '', /^[a-z0-9][a-z0-9_-]{1,127}$/)
for (const digest of [checkpoint, tournament]) assert.match(digest ?? '', /^[a-f0-9]{64}$/)
const endpoint = `/admin/runs/${run}/branches/${branch}/calendar-tour`
let attemptedMutation = false
const browser = await launch((kind, data) => {
  if (kind === 'Network.requestWillBeSent' && data.request.url.startsWith(origin)
    && data.request.method !== 'GET') attemptedMutation = true
})
try {
  const expression = (code, ...args) => browser.evaluate(
    '(' + code.toString() + ')(' + args.map(value => JSON.stringify(value)).join(',') + ')')
  await browser.navigate(origin + '/health')
  await browser.until('loopback health document', () => expression(expected =>
    location.origin === expected && location.pathname === '/health' && document.readyState === 'complete', origin), 20000)
  const arms = []
  for (const arm of ['A', 'B', 'B', 'A']) {
    arms.push(await expression(async (kind, path, run, branch, head, checkpoint, tournament) => {
      const start = performance.now()
      const response = await fetch(path + (kind === 'B' ? '/action-inspection' : ''), {
        method: 'GET', cache: 'no-store', credentials: 'same-origin', redirect: 'error',
      })
      const headers = performance.now()
      if (response.status !== 200 || !response.headers.get('Content-Type')?.includes('application/json')) {
        throw new Error('Unexpected local route response')
      }
      const bytes = await response.arrayBuffer()
      const body = performance.now()
      const view = JSON.parse(new TextDecoder().decode(bytes))
      const parsed = performance.now()
      if (view.run_id !== run || view.branch_id !== branch || view.saved_head_revision_id !== head || !view.saved
        || view.checkpoint_fingerprint !== checkpoint || view.tour_fingerprint !== tournament) {
        throw new Error('Signed source differs')
      }
      const {schema_version, state, action_state, current_ranking, ...common} = view
      let normalized
      if (kind === 'A' && schema_version === 'calendar_tour_inspection.v1' && state && action_state === undefined) {
        const {schema_version, rankings, receipts, transitions, ...selected} = state
        if (!schema_version || !rankings.length || !Array.isArray(receipts) || !Array.isArray(transitions)) {
          throw new Error('Incomplete Full Tour')
        }
        normalized = {...common, action_state:selected, current_ranking:rankings[rankings.length - 1]}
      } else if (kind === 'B' && schema_version === 'gen2_calendar_tour_action_inspection.v1' && !state
        && action_state && current_ranking && !Object.hasOwn(action_state, 'rankings')
        && !Object.hasOwn(action_state, 'receipts') && !Object.hasOwn(action_state, 'transitions')) {
        normalized = {...common, action_state, current_ranking}
      } else {
        throw new Error('Mismatched Action contract')
      }
      if (normalized.action_state.week.season_index !== 1 || normalized.action_state.week.week !== 18) {
        throw new Error('Wrong generated position')
      }
      const canonical = item => Array.isArray(item) ? item.map(canonical) : item !== null && typeof item === 'object'
        ? Object.fromEntries(Object.keys(item).sort().map(key => [key, canonical(item[key])])) : item
      const hash = async buffer => Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', buffer)))
        .map(value => value.toString(16).padStart(2, '0')).join('')
      return {arm:kind, bytes:bytes.byteLength, first_headers_ms:headers - start, body_ms:body - start,
        ready_json_ms:parsed - start, full_body_sha:await hash(bytes),
        projected_sha:await hash(new TextEncoder().encode(JSON.stringify(canonical(normalized))))}
    }, arm, endpoint, run, branch, head, checkpoint, tournament))
  }
  assert.equal(attemptedMutation, false)
  assert.equal(new Set(arms.map(row => row.projected_sha)).size, 1)
  for (const arm of ['A', 'B']) assert.equal(new Set(arms.filter(row => row.arm === arm).map(row => row.full_body_sha)).size, 1)
  assert.ok(arms[0].bytes > arms[1].bytes)
  console.log(JSON.stringify({arms, writes:0, scope:'local document fetch + JSON parse, warm runtime; no Managed page'}))
} finally { await browser.close() }
