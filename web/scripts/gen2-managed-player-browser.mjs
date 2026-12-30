// Follow a qualifier from a Saved roster to the actual matches in that publication.
import assert from 'node:assert/strict'
import {launch} from './phase6-chrome.mjs'

const [origin, path, revision, player, points, count, qualificationRevision] = process.argv.slice(2)
assert.match(origin, /^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
assert.match(path, /^\/admin\/gen2\/run-[a-f0-9]+\/branch-[a-f0-9]+$/)
const reads = []
const writes = []
const browser = await launch((kind, data) => {
  if (kind !== 'Network.requestWillBeSent') return
  const {method,url} = data.request
  if (method !== 'GET') writes.push(method)
  if (['Fetch','XHR'].includes(data.type)) reads.push(new URL(url))
})

try {
  function wait(label, check, ...args) {
    const script = '(' + check.toString() + ')(document.querySelector(\'[aria-label="Saved sporting history"]\')'
      + args.map(x => ',' + JSON.stringify(x)).join('') + ')'
    return browser.until(label, () => browser.evaluate(script), 15000)
  }
  function click(label) {
    return wait(label, (_, label) => {
      const item = [...document.querySelectorAll('button')].find(el =>
        (el.getAttribute('aria-label') ?? el.textContent.trim()) === label && !el.disabled && el.checkVisibility())
      if (!item) return false
      item.click()
      return true
    }, label)
  }

  await browser.beforeDocument("localStorage.setItem('squash-engine-language-v1','en')")
  await browser.navigate(origin + path)
  await click('Load Saved revisions')
  await click(revision)
  await click('Players in Saved world')
  await wait('Saved directory', area => {
    const field = area?.querySelector('input[type="search"]')
    if (!field || field.disabled) return false
    field.focus()
    return true
  })
  await browser.fill(player)
  await click('Search players')
  await wait('Filtered qualifier', (area,id) => {
    const rows = area?.querySelectorAll('li button')
    if (rows?.length !== 1 || !rows[0].textContent.includes(id) || rows[0].disabled) return false
    rows[0].click()
    return true
  },player)
  await click('Player career events')
  await wait('Saved career event coverage', area => {
    const section = area?.querySelector('[aria-label="Recorded career events"]')
    return section?.innerText.includes('Selected Saved position: S1 · W5')
      && section.innerText.includes('Recorded transitions: S1 · W2 – S1 · W5 (4)')
  })
  await click('Back · Player’s Official ranking history')
  await click('Ranking milestones')
  await wait('Recorded ranking milestones and original publication coverage', area => {
    const section = area?.querySelector('[aria-label="Recorded ranking milestones"]')
    return section?.innerText.includes('S1 · W1 – S1 · W5')
      && section.innerText.includes('5 publications') && section.innerText.includes('First recorded rank')
  })
  await click('Back · Player’s Official ranking history')
  await click('Confirmed tournament history')
  await wait('Independent confirmed tournament history', (area, points, count) => {
    const rows = area?.querySelectorAll('[aria-label="Player tournament history"] li')
    if (rows?.length !== 1) return false
    const paragraphs = [...rows[0].querySelectorAll('p')].map(p => p.innerText)
    const parts = paragraphs.map(text => text.match(/^Awarded points · Qualifying: (\d+) · Main draw: (\d+)$/)).find(Boolean)
    const wins = paragraphs.map(text => text.match(/^Wins: (\d+) · Losses: (\d+)\b/)).find(Boolean)
    return parts && wins && Number(parts[1])+Number(parts[2]) === points
      && Number(wins[1])+Number(wins[2]) === count
  }, Number(points), Number(count))
  await click('Player matches · Generated synthetic-neutral-w52')
  await wait('Matches from tournament history', (area, count) =>
    area?.querySelectorAll('input[type="checkbox"]').length === count, Number(count))
  await click('Back · Confirmed tournament history')
  await wait('Tournament history restored', area =>
    !!area?.querySelector('[aria-label="Player tournament history"]'))
  await click('Back · Player’s Official ranking history')
  await click('Points breakdown S1 · W4')
  await wait('Earlier publication', area => area?.innerText.includes('No tournaments counted in this publication.'))
  await wait('Saved points after confirmation', (area, points) =>
    area?.querySelector('[aria-label="Points breakdown S1 · W5"]')?.textContent === points, points)
  await click('Points breakdown S1 · W5')
  await click('Player matches · synthetic-neutral-w52')
  await wait('Only this player’s matches', (area, count) => {
    const rows = area?.querySelectorAll('input[type="checkbox"]')
    if (rows?.length !== count || rows[0].disabled) return false
    rows[0].click()
    return true
  }, Number(count))
  await click('Load selected match details (1/8)')
  await wait('Rally evidence', area => !!area?.querySelector('article table tbody tr'))
  await click('Back · Player’s Official ranking history')
  await wait('Selection restored', area => !!area?.querySelector('[aria-label="Counted points breakdown"]'))
  await click('Back · Players in Saved world')
  await wait('Query restored', (area, id) => area?.querySelector('input[type="search"]')?.value === id, player)

  const history = reads.filter(url => url.pathname.endsWith('/sport-history'))
  assert(history.some(url => url.searchParams.get('q') === player))
  assert(history.some(url => url.searchParams.get('kind') === 'player-ranking-milestones' && url.searchParams.get('player_id') === player))
  assert(history.some(url => url.searchParams.get('kind') === 'player-results' && url.searchParams.get('player_id') === player))
  assert(history.some(url => url.searchParams.get('kind') === 'player-matches' && url.searchParams.get('player_id') === player))
  assert(history.every(url => url.pathname.endsWith('/saved-revisions/' + revision + '/sport-history')))
  // Open the earlier Saved qualification without consulting the later result.
  const cutoff = reads.length
  await browser.navigate(origin + path)
  await click('Load Saved revisions')
  await click(qualificationRevision)
  await click('Players in Saved world')
  await wait('Earlier Saved player directory', area => {
    const field = area?.querySelector('input[type="search"]')
    if (!field || field.disabled) return false
    field.focus()
    return true
  })
  await browser.fill(player)
  await click('Search players')
  await wait('Same qualifier in the earlier revision', (area,id) => {
    const item = [...(area?.querySelectorAll('li button') ?? [])].find(el => el.textContent.includes(id))
    if (!item || item.disabled) return false
    item.click()
    return true
  },player)
  await click('Matches in unconfirmed tournaments')
  await wait('Actual match before tournament confirmation', area => {
    const boxes = area?.querySelectorAll('input[type="checkbox"]')
    if (boxes?.length !== 1 || boxes[0].disabled) return false
    boxes[0].click()
    return true
  })
  await click('Load selected match details (1/8)')
  await wait('Rally evidence at earlier Saved revision', area => !!area?.querySelector('article table tbody tr'))
  const earlierReads = reads.slice(cutoff).filter(url =>
    url.pathname.endsWith('/sport-history') || url.pathname.endsWith('/match-details') || url.pathname.endsWith('/ranking'))
  assert(earlierReads.every(url => url.pathname.includes('/saved-revisions/' + qualificationRevision + '/')))
  assert(earlierReads.some(url => url.pathname.endsWith('/sport-history')
    && url.searchParams.get('kind') === 'player-open-matches' && url.searchParams.get('player_id') === player))
  assert(earlierReads.some(url => url.pathname.endsWith('/match-details')))
  assert.deepEqual(writes, [])
} finally {
  await browser.close()
}
