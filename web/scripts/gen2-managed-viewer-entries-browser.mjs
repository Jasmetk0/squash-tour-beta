import assert from 'node:assert/strict'
import {launch} from './phase6-chrome.mjs'

const [origin, run, historic, latest] = process.argv.slice(2)
assert.match(origin ?? '', /^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
for (const value of [run,historic,latest]) assert.match(value ?? '', /^[A-Za-z0-9_-]{1,128}$/)
const requests = []
const browser = await launch((kind, data) => {
  if (kind === 'Network.requestWillBeSent' && data.request.url.startsWith(origin + '/')) {
    requests.push({path:new URL(data.request.url).pathname,method:data.request.method})
  }
})
try {
  const expr = (code, ...args) => browser.evaluate('(' + code.toString() + ')(' + args.map(x => JSON.stringify(x)).join(',') + ')')
  const visible = value => browser.until(value, () => expr(value => document.body?.innerText.includes(value), value), 20000)
  const click = value => browser.until(value, () => expr(value => {
    const link = [...document.querySelectorAll('a')].find(item => item.textContent.trim() === value)
    if (!link || !link.checkVisibility()) return false
    link.click()
    return true
  }, value), 20000)
  const viewer = `/viewer/gen2/runs/${run}`
  await browser.navigate(origin + '/admin/gen2')
  // The starting page stores its own language once; an earlier choice would be overwritten.
  await browser.until('the starting language', () => expr(() => localStorage.getItem('squash-engine-language-v1') !== null), 20000)
  await expr(() => localStorage.setItem('squash-engine-language-v1', 'en'))
  await browser.navigate(origin + '/admin/gen2')
  await click('Published entries (Browser generated tour)')
  await visible('Gen II Viewer: entries')
  await visible(latest)
  await visible('Generated native portfolio B')
  await click('Generated native portfolio A')
  await visible('Editions in this revision')
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), latest)
  await click('Edition scores')
  await visible('No confirmed results in this revision.')
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), latest)
  await click('Entries in this revision')
  await click('Editions in this revision')
  await visible('Generated native portfolio B')
  await browser.navigate(`${origin}${viewer}?revision_id=${historic}`)
  await visible(historic)
  await visible('Generated native portfolio A')
  assert.equal(await expr(() => document.body.innerText.includes('Generated native portfolio B')), false)
  await click('Generated native portfolio A')
  await visible('Provisional')
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), historic)
  await click('Entry history')
  await visible('Published Entry history')
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), historic)
  assert.equal(await expr(() => document.body.innerText.includes('S1 W5 · slot 2')), false)
  await click('Latest Saved overview')
  await visible('S1 W5 · slot 2')
  await click('S1 W3 · slot 1')
  await visible('Provisional')
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), historic)
  assert.ok(requests.some(r => r.path === viewer + '/entry-history'))
  await click('Official ranking')
  await visible('S1 W3')
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), historic)
  // Reuse the same real career and its Saved historical revision for native
  // roster acceptance. Do not select by table name (names need not be unique).
  await click('Players')
  await visible('Players in Saved revision')
  await visible('S1 W3')
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), historic)
  const readPage = async (revision, offset = 0) => expr(async (viewer, revision, offset) => {
    const query = new URLSearchParams({revision_id:revision, offset:String(offset)})
    const response = await fetch(viewer + '/players?' + query, {cache:'no-store', credentials:'same-origin'})
    if (!response.ok) throw Error('Saved roster HTTP ' + response.status)
    return response.json()
  }, viewer, revision, offset)
  const earlyPage = await readPage(historic)
  const middlePage = await readPage(historic, 30)
  const tail = await readPage(historic, 60)
  assert.equal(earlyPage.revision_id, historic)
  assert.equal(earlyPage.rows.length, 30)
  assert.equal(middlePage.rows.length, 30)
  assert.equal(tail.offset, 60)
  assert.ok(tail.rows.length > 0)
  assert.deepEqual(tail.week, {season_index:0,week:3})
  const selected = tail.rows.at(-1)
  assert.deepEqual(Object.keys(selected).sort(), [
    'age','country_code','display_name','player_id','status','tour_entry_season_index','tour_entry_week'
  ].sort())
  assert.ok(![...earlyPage.rows,...middlePage.rows].some(row => row.player_id === selected.player_id))

  const playerLinks = () => expr(() => [...document.querySelectorAll('tbody tr a')].map(link => {
    const params = new URL(link.href).searchParams
    return {player:params.get('player_id'),revision:params.get('revision_id')}
  }))
  const expectPage = async page => {
    await browser.until('Saved roster page ' + page.offset, async () => {
      const links = await playerLinks()
      return links.length === page.rows.length && links.every((link,index) =>
        link.player === page.rows[index].player_id && link.revision === historic)
    }, 20000)
  }
  await expectPage(earlyPage)
  await click('Next page')
  await expectPage(middlePage)
  await click('Next page')
  await expectPage(tail)
  await browser.until('Exact Saved player outside first 60', () => expr((player, revision) => {
    const link = [...document.querySelectorAll('tbody tr a')].find(item => {
      const params = new URL(item.href).searchParams
      return params.get('player_id') === player && params.get('revision_id') === revision
    })
    if (!link || !link.checkVisibility()) return false
    link.click()
    return true
  }, selected.player_id, historic), 20000)
  await visible('All players in this revision')
  const expectedCells = [
    selected.display_name, selected.country_code, String(selected.age),
    selected.status === 'active' ? 'Active' : 'Retired',
    selected.tour_entry_season_index === null ? '—'
      : 'S' + (selected.tour_entry_season_index + 1) + ' W' + selected.tour_entry_week
  ]
  const exactMatches = actual => actual.length === 1 && JSON.stringify(actual[0]) === JSON.stringify(expectedCells)
  const cells = () => expr(() => [...document.querySelectorAll('tbody tr')].map(row =>
    [...row.querySelectorAll('td')].map(cell => cell.textContent.trim())))
  await browser.until('Exact public identity cells', async () => exactMatches(await cells()), 20000)
  const exactUrl = new URLSearchParams({view:'players',revision_id:historic,player_id:selected.player_id})
  assert.equal(await expr(() => new URLSearchParams(location.search).get('player_id')), selected.player_id)
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), historic)

  // A fresh document and the existing global language preference must not
  // change the selected revision, row, or public/hidden boundary.
  await expr(() => localStorage.setItem('squash-engine-language-v1', 'cs'))
  await browser.navigate(origin + viewer + '?' + exactUrl)
  await visible('Viewer Gen II: hráči')
  await visible('Hráči v uložené revizi')
  await visible(selected.display_name)
  assert.equal(await expr(() => new URLSearchParams(location.search).get('revision_id')), historic)
  await expr(() => localStorage.setItem('squash-engine-language-v1', 'en'))
  await browser.navigate(origin + viewer + '?' + exactUrl)
  await visible('All players in this revision')
  await browser.until('Same exact player after reload', async () => exactMatches(await cells()), 20000)
  await click('Latest Saved overview')
  await visible('S1 W9')
  await visible(latest)
  assert.equal(await expr(() => new URLSearchParams(location.search).get('player_id')), null)
  await browser.navigate(origin + viewer + '?view=players&revision_id=' + historic + '&player_id=unknown-native-player')
  await visible('The Saved players are unavailable.')
  assert.deepEqual(await cells(), [])
  await browser.navigate(origin + viewer + '?view=players&revision_id=' + latest)
  await visible('Players in Saved revision')
  await visible('S1 W9')
  await click('Published entries')
  await visible('Generated native portfolio B')
  await browser.navigate(`${origin}${viewer}?revision_id=unknown-saved-id`)
  await visible('The Saved Entry view is unavailable.')
  assert.equal(await expr(() => document.body.innerText.includes('Provisional')), false)
  assert.ok(requests.some(r => r.path === viewer + '/entries'))
  assert.ok(requests.some(r => r.path === viewer + '/edition-scores'))
  assert.ok(requests.some(r => r.path === viewer + '/players'))
  assert.ok(requests.every(r => r.method === 'GET'))
  console.log(JSON.stringify({latest,historic,writes:0}))
} catch (error) {
  // Synthetic public data only; preserve actionable failure context in CI.
  try {
    console.error(JSON.stringify({url:await browser.evaluate('location.href'),
      body:(await browser.evaluate('document.body?.innerText || ""')).slice(0,3000),
      requests:requests.slice(-30)}))
  } catch { /* Browser may already have exited. */ }
  throw error
} finally {
  await browser.close()
}
