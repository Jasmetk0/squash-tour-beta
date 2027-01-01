// A user who only reads: opens tournaments, players, rankings, old positions and the public pages with real clicks.
// node browser_read.mjs ADMIN_PAGE   (started by browser_play.py --script browser_read.mjs). Nothing is executed or saved.
// Each row: the click, the time until every answer is there and painted, the requests it made.
import {createRequire} from 'node:module'
const {chromium} = createRequire(import.meta.url)('playwright')

const [admin] = process.argv.slice(2)
const browser = await chromium.launch()
const page = await browser.newPage({viewport: {width: 1400, height: 1000}, locale: 'cs-CZ'})
page.setDefaultTimeout(300_000)
const open = new Map()
let asked = []
page.on('request', request => open.set(request, Date.now()))
const ended = async request => {
  const since = open.get(request); open.delete(request)
  const url = new URL(request.url())
  if (since && !url.pathname.startsWith('/assets')) asked.push([Date.now() - since, request.method(), url.pathname.replace(/[0-9a-f]{32}/g, '#').replace(/^\/api/, ''), url.search.slice(0, 90)])
}
page.on('requestfinished', ended); page.on('requestfailed', ended)

// Done when nothing is asked any more for 120 ms; that quiet time is not counted.
const settled = async since => {
  for (let quiet = Date.now(), last = quiet; ;) {
    await page.waitForTimeout(10)
    if (open.size) quiet = last = Date.now()
    else if (Date.now() - quiet > 120) {
      await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))))
      return last - since
    }
  }
}
const timed = async (name, act) => {
  await page.waitForTimeout(700); asked = []
  const since = Date.now()
  try { await act() } catch (error) { console.log(JSON.stringify({kind: 'missing', name, error: String(error).slice(0, 160)})); return false }
  const ms = await settled(since)
  const alert = await page.evaluate(() => document.querySelector('[role=alert]')?.textContent?.slice(0, 200))
  console.log(JSON.stringify({kind: 'read', name, ms, ...(alert ? {alert} : {}), requests: asked.sort((a, b) => b[0] - a[0]).slice(0, 4)}))
  return true
}
const buttons = text => page.locator('button:enabled', {hasText: text})
const click = (name, text, n = 0) => timed(name, () => buttons(text).nth(n).click({timeout: 4000}))

const expand = () => page.evaluate(() => { for (const d of document.querySelectorAll('details')) d.open = true })

await timed('open', async () => {
  await page.goto(admin)
  await page.waitForFunction(() => /Uložit turnajovou kariéru/.test(document.body.innerText))
})
await timed('expand all', expand)
await click('closed tournament W3', /^W3 · .*B01/)
await click('another of W3', /^W3 · .*B02/)
await click('closed tournament W12', /^W12 · /)
await click('closed tournament W17', /^W17 · /)
await click('past entry list', 'Zobrazit přihlášené')
await click('older tournaments', 'Starší turnaje')
await click('saved positions', 'Načíst uložené revize')
await click('open a saved position', /^gen2-saved-/, Number(process.env.POSITION ?? 1))
const sport = page.locator('section[aria-label="Historie sportovního stavu"]')
const inSport = (name, text, n = 0) => timed(name, () => sport.locator('button:enabled', {hasText: text}).nth(n).click({timeout: 4000}))
const labels = process.env.LIST && await sport.locator('button').allTextContents()
if (labels) console.log(JSON.stringify({kind: 'list', rows: labels}))
await inSport('ranking', /žebříček/i)
await inSport('points of a player', /^[1-9][0-9]*$/)
await inSport('published rankings', /zveřejn|publikac/i)
await inSport('players', /^(Hráči|Uložení hráči|.*hráči.*)$/i)
await inSport('a player', / · /)
await inSport('results of the player', 'Potvrzená turnajová historie')
await inSport('a tournament of the player', /zápas|FAX World/i)
await inSport('editions', 'Uložené turnaje')
await inSport('results of an edition', 'Potvrzené výsledky a body')
await inSport('editions again', 'Uložené turnaje')
await inSport('matches of an edition', 'Potvrzené zápasy')
await timed('two match details', async () => {
  const boxes = sport.locator('input[type=checkbox]:enabled')
  await boxes.nth(0).check({timeout: 4000}); await boxes.nth(1).check({timeout: 4000})
  await sport.locator('button:enabled', {hasText: /detail/i}).first().click({timeout: 4000})
})
const run = admin.match(/gen2\/([^/]+)\//)[1]
const go = (name, text, n = 0) => timed(name, () => page.locator('main a, a').filter({hasText: text}).nth(n).click({timeout: 4000}))
await timed('viewer: entries', () => page.goto(new URL(`/viewer/gen2/runs/${run}`, admin).href))
await go('viewer: an edition', /FAX World/)
await go('viewer: scores', /Výsledky|skóre/i)
await go('viewer: ranking', 'Oficiální žebříček')
await go('viewer: players', /^Hráči$/)
await timed('viewer: a player', () => page.locator('td a').first().click({timeout: 4000}))
await browser.close()
