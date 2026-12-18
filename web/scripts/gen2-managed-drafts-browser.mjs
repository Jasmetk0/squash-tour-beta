import assert from 'node:assert/strict'
import {launch} from './phase6-chrome.mjs'

const [origin, run, branch, phase, selection] = process.argv.slice(2)
assert.match(origin ?? '', /^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
assert.match(run ?? '', /^run-[a-f0-9]+$/)
assert.match(branch ?? '', /^branch-[a-f0-9]+$/)
assert(['edit','reopen','empty','advance','restore','promote','promoted-reopen','promoted-main'].includes(phase))
const writes = []
const padded = selection === 'padded'
const mainSlots = padded ? [3,4,5,6] : [2,3,4]
const playedMatches = padded ? 20 : 9

const track = (kind, data) => {
  if (kind === 'Network.requestWillBeSent' && data.request.method === 'POST') writes.push(new URL(data.request.url).pathname)
}
let browser
try {
  browser = await launch(track)
} catch (error) {
  // A transient CDP bootstrap timeout occurs before any app navigation.
  // Never retry an Admin interaction or a command from this acceptance script.
  if (!/^Chrome timeout on (Network.enable|Page.enable|Page.bringToFront)$/.test(error.message)) throw error
  assert.deepEqual(writes, [])
  browser = await launch(track)
}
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
  async function careerAction(name) {
    await click('Review: ' + name)
    await click('Execute tournament command')
    await expectText('Command executed in the Working Draft.')
  }
  async function careerSave(week) {
    await click('Save tournament career')
    await expectText(`S1 · W${week} · Saved`)
  }
  async function adoptionUnavailable() {
    await browser.until('Entry action remains unavailable', () => expr(() => [...document.querySelectorAll('button')]
      .some(el => el.textContent.trim() === 'Review: Adopt ranked field and draw' && el.matches(':disabled'))), 20000)
  }
  async function filter(operation) {
    await browser.until('attention filter ' + operation, () => expr(operation => {
      const field = [...document.querySelectorAll('label')].find(l =>
        l.firstChild?.textContent.trim() === 'Affected operation')?.control
      if (!field || field.disabled || ![...field.options].some(option => option.value === operation)) return false
      field.value = operation
      field.dispatchEvent(new Event('change', {bubbles:true}))
      return true
    }, operation), 20000)
  }
  async function checkAttention(name) {
    await expectText('Drafts with blockers: 1.')
    await expectText('Optional unknown value · prize_money_table')
    await filter('announce')
    await browser.until('Announcement alone leaves Seed out', () => expr(() => !document.body.innerText.includes('Required input · seed')), 20000)
    await filter('simulate')
    await expectText('Required input · seed')
    await browser.until('Non-blocking prizes absent for Simulate', () => expr(() =>
      !document.body.innerText.includes('Optional unknown value · prize_money_table')), 20000)
    await click('Repair seed · ' + name)
    await browser.until('Exact repair field focus', () => expr(name => {
      const label = [...document.querySelectorAll('label')].find(l => l.textContent.trim() === 'Draft name')
      return label?.control?.value === name && document.activeElement?.labels?.[0]?.textContent.trim() === 'Seed'
    }, name), 20000)
    await filter('all')
  }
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
    await checkAttention('Incomplete tournament')
    assert.deepEqual(writes.map(path=>path.split('/').at(-1)), ['preview','execute','save'])
  } else if (phase === 'reopen') {
    await expectText('Saved internal drafts: 1. Working: 1.')
    await expectText('Incomplete tournament · Saved')
    await expectText('Unresolved dependency · source_package_id')
    await checkAttention('Incomplete tournament')
    assert.deepEqual(writes, [])
  } else if (phase === 'advance') {
    await expectText('Drafts with blockers: 1.')
    await click('Review: Advance week')
    await click('Execute tournament command')
    await expectText('S1 · W2 · Working Draft')
    await click('Save tournament career')
    await expectText('S1 · W2 · Saved')
    await expectText('Saved internal drafts: 1. Working: 1.')
    await expectText('Drafts with blockers: 1.')
    assert.deepEqual(writes.map(path=>path.split('/').at(-1)), ['preview','execute','save'])
  } else if (phase === 'promote') {
    await expectText('Saved internal drafts: 0. Working: 0.')
    await click('Load reviewed source into Draft')
    assert.deepEqual(writes, [], 'selecting the frozen source does not persist it')
    await click('Review internal draft')
    await click('Confirm internal draft')
    await expectText('Save the complete Draft before reviewing the schedule.')
    await adoptionUnavailable()
    await click('Save internal draft')
    await expectText('Saved internal drafts: 1. Working: 1.')
    await click('Review Edition schedule')
    await expectText('Scheduling does not open entries or create a draw.')
    assert.equal(writes.length,4,'Schedule preview is not an execution')
    await adoptionUnavailable()
    await click('Confirm Edition schedule')
    await expectText('Schedule is awaiting Save.')
    await adoptionUnavailable()
    await careerSave(1)
    await expectText('Scheduled and Saved. Waiting for the announcement week.')
    await adoptionUnavailable()
    for (const week of [2,3,4]) {
      await careerAction('Advance week')
      await careerSave(week)
      if (week === 3) await expectText('Announced. Entries wait for the Saved play week.')
      if (week < 4) await adoptionUnavailable()
    }
    await expectText('Entries and draw are ready for review in the career actions.')
    await careerAction('Adopt ranked field and draw')
    await careerSave(4)
    await expectText('The draft is retained as a record.')
    for (const slot of padded ? [1,2] : [1]) {
      await expectText(`Next slot ${slot} · Qualification`)
      await careerAction('Play slot')
      await careerSave(4)
    }
    await expectText(`Next slot ${mainSlots[0]} · Main draw`)
    assert.equal(writes.length,padded ? 24 : 21)
  } else if (phase === 'promoted-reopen') {
    await expectText('S1 · W4 · Saved')
    await expectText(`Next slot ${mainSlots[0]} · Main draw`)
    await expectText('The draft is retained as a record.')
    assert.deepEqual(writes, [])
  } else if (phase === 'promoted-main') {
    await expectText('S1 · W4 · Saved')
    for (const slot of mainSlots) {
      await expectText(`Next slot ${slot} · Main draw`)
      await careerAction('Play slot')
    }
    await expectText(`Played matches: ${playedMatches}`)
    await careerSave(4)
    await careerAction('Confirm tournament result')
    await careerSave(4)
    await careerAction('Advance week')
    await careerSave(5)
    await expectText('Saved ranking')
    await expectText('Tournament points')
    await expectText(`Played matches: ${playedMatches}`)
    assert.equal(writes.length,padded ? 15 : 13)
  } else if (phase === 'restore') {
    assert.match(selection ?? '', /^[A-Za-z0-9_-]{1,128}$/)
    await expectText('Drafts with blockers: 1.')
    await click('Load Saved revisions')
    await click(selection)
    await click('Review Restore')
    assert.deepEqual(writes, [], 'history and Restore review must not write')
    await click('Confirm Restore of this Branch')
    await expectText('Restore created a new Saved revision. The previous history is preserved.')
    await expectText('Saved internal drafts: 0. Working: 0.')
    assert(!await expr(() => document.body.innerText.includes('Incomplete tournament')))
    assert.equal(writes.length, 1)
    assert(writes[0].endsWith('/saved-revisions/' + selection + '/restore'))
  } else {
    await expectText('Saved internal drafts: 0. Working: 0.')
    await expectText('Drafts with blockers: 0.')
    assert(!await expr(() => document.body.innerText.includes('Incomplete tournament')))
    assert.deepEqual(writes, [])
  }
  console.log(JSON.stringify({writes:writes.length}))
} finally {
  await browser.close()
}
