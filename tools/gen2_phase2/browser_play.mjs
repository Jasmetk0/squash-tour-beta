// A user with a mouse: plays a managed career in Chromium and reports how long every click lets them wait.
// node browser_play.mjs PAGE STEPS PAUSE_BEFORE_REVIEW PAUSE_BEFORE_EXECUTE   (pauses in ms) [CPU_PROFILES_OF_EACH_SAVE]
// REQUESTS=1 prints them for every click: what the server was asked, when, for how long, and how much it sent.
// SHOWN=prefix keeps the text of the page after each step, without IDs of revisions and digests.
import {createHash} from 'node:crypto'
import {writeFileSync} from 'node:fs'
import {createRequire} from 'node:module'
const {chromium} = createRequire(import.meta.url)('playwright')

const [page_, steps, before, reading, deciding, profile] = process.argv.slice(2)
const ORDER = [/automatic|přihláš|Entry/i, /Confirm tournament result|Potvrdit výsledek/, /Play slot|Odehrát slot/,
  /Advance week|Posunout týden/, /Transition season|Převést sezónu/]
const browser = await chromium.launch()
const page = await browser.newPage({viewport: {width: 1280, height: 800}})
const errors = []
page.on('pageerror', error => errors.push(String(error)))

// Every answer of the server during a click: path, start after the click, server and transfer time in ms, size.
let requests = [], clicked = Date.now()
page.on('requestfinished', async request => {
  const t = request.timing(), mine = requests, origin = clicked
  const sizes = await request.sizes().catch(() => ({responseBodySize: 0}))
  mine.push([request.method() + ' ' + new URL(request.url()).pathname.replace(/^.*(calendar-tour|branches)/, '$1').replace(/[0-9a-f]{24,}/g, '#'),
    Math.round(t.startTime - origin), Math.round(t.responseStart - t.requestStart), Math.round(t.responseEnd - t.responseStart),
    Math.round(sizes.responseBodySize / 1024)])
})
const session = profile ? await page.context().newCDPSession(page) : null

// Times run inside the page: from the click until the wanted state is painted.
await page.addInitScript(() => {
  const buttons = () => [...document.querySelectorAll('button')]
  const named = text => buttons().find(row => new RegExp(text, 'i').test(row.textContent))
  window.measured = {
    named,
    reviews: () => buttons().filter(row => /^\s*(Zkontrolovat|Review): /.test(row.textContent) && !row.disabled)
      .map(row => row.textContent.trim()),
    press: (text, exact) => new Promise((done, failed) => {
      const button = exact ? buttons().find(row => row.textContent.trim() === text) : named(text)
      if (!button || button.disabled) return failed(Error('No such button: ' + text))
      const start = performance.now()
      button.click()
      const look = () => {
        if (document.querySelector('[role=alert]')) return failed(Error(document.querySelector('[role=alert]').textContent))
        const busy = /Probíhá požadavek|Request in progress/.test(document.body.innerText)
        if (busy || performance.now() - start < 8) return requestAnimationFrame(look)
        requestAnimationFrame(() => done(performance.now() - start))
      }
      requestAnimationFrame(look)
    }),
  }
})
const press = async (text, exact = false) => {
  requests = []; clicked = Date.now()
  const waited = await page.evaluate(([a, b]) => window.measured.press(a, b), [text, exact])
  if (process.env.REQUESTS) console.log(JSON.stringify({kind: 'click', text, ms: Math.round(waited), requests}))
  return waited
}
const once = () => page.evaluate(() => document.querySelector('main, body').innerText
  .replace(/gen2-saved-[0-9a-f]+|[0-9a-f]{32,}|[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}/g, '#'))

// Some panels load after the click is answered. The compared text is the one that no longer changes.
const shown = async () => {
  for (let text = await once(), same = 0; ; ) {
    await page.waitForTimeout(100)
    const next = await once()
    same = next === text ? same + 1 : 0
    text = next
    if (same === 4) return text
  }
}

const opened = Date.now()
await page.goto(page_)
await page.waitForFunction(() => /(Uložit turnajovou kariéru|Save tournament career)/.test(document.body.innerText), null, {timeout: 300_000})
console.log(JSON.stringify({kind: 'open', s: (Date.now() - opened) / 1000, ...(process.env.REQUESTS ? {requests} : {})}))
const digest = createHash('sha256')
for (let step = 0; step < Number(steps); step++) {
  const ready = await page.evaluate(() => window.measured.reviews())
  const action = ORDER.map(rule => ready.find(row => rule.test(row))).find(Boolean)
  if (!action) { console.log(JSON.stringify({kind: 'stop', ready})); break }
  await page.waitForTimeout(Number(before))
  const review = await press(action, true)
  await page.waitForTimeout(Number(reading))
  const execute = await press('Provést turnajový příkaz|Execute tournament command')
  await page.waitForTimeout(Number(deciding))
  if (session) { await session.send('Profiler.enable'); await session.send('Profiler.start') }
  const save = await press('Uložit turnajovou kariéru|Save tournament career')
  if (session) {
    const {profile: found} = await session.send('Profiler.stop')
    writeFileSync(profile + step + '.cpuprofile', JSON.stringify(found))
    console.log(JSON.stringify({kind: 'save', requests}))
  }
  const text = await shown()
  if (process.env.SHOWN) writeFileSync(process.env.SHOWN + step + '.txt', text)
  digest.update(text)
  console.log(JSON.stringify({kind: 'step', action, ms: [review, execute, save].map(Math.round), shown: digest.copy().digest('hex').slice(0, 16)}))
}
if (errors.length) console.log(JSON.stringify({kind: 'errors', errors}))
await browser.close()
