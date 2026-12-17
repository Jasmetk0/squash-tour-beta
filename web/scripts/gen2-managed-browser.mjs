// Test the real built managed Admin on the same local origin as its API.
import assert from 'node:assert/strict'
import {launch} from './phase6-chrome.mjs'

const [origin, phase] = process.argv.slice(2)
assert.match(origin ?? '', /^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
const name = phase.startsWith('tour-') ? 'Browser generated tour'
  : phase === 'manual-recover' ? 'Interrupted native creation' : 'Browser authored career'
const observed = []
const browser = await launch((kind, data) => {
  if (kind === 'Network.requestWillBeSent' && data.request.method === 'POST') {
    observed.push(new URL(data.request.url).pathname)
  }
})
try {
  const expr = (code, ...args) => browser.evaluate('(' + code.toString() + ')(' + args.map(x => JSON.stringify(x)).join(',') + ')')
  const text = value => browser.until(value, () => expr(value => document.body?.innerText.includes(value), value), 20000)
  const click = (tag, value) => browser.until(value, () => expr((tag,value) => {
    const item = [...document.querySelectorAll(tag)].find(e => e.textContent.trim() === value)
    if (!item || item.matches(':disabled') || !item.checkVisibility()) return false
    item.click()
    return true
  }, tag, value), 20000)
  const fill = async (label, value) => {
    await browser.until(label, () => expr(label => {
      const field = [...document.querySelectorAll('label')].find(l => l.textContent.trim() === label)?.control
      if (!field || field.disabled || !field.checkVisibility()) return false
      field.focus()
      field.select()
      return true
    }, label), 20000)
    await browser.fill(value)
  }
  async function visit(path) {
    await browser.navigate(origin + path)
    await browser.until('same-origin Admin', () => expr((url,path) =>
      location.origin === url && location.pathname === path && document.readyState === 'complete', origin, path), 20000)
  }

  await visit('/admin/runs/new')
  await expr(() => localStorage.setItem('squash-engine-language-v1', 'en'))
  await visit('/admin/runs/new')
  await click('a', 'Gen II careers (experimental)')

  async function addPlayer(label) {
    await fill('Player name', label)
    await click('button', 'Review player')
    await click('button', 'Confirm player')
    await text(label + ' (CZE)')
  }

  if (phase === 'manual-create') {
    await text('No native careers.')
    await fill('Run name', name)
    await click('button', 'Review career creation')
    await click('button', 'Confirm career creation')
    await click('a', 'Open newly created career')
    await text('Saved players: 0. Draft players: 0.')
    await addPlayer('Generated Alice')
    await addPlayer('Generated Bea')
    await text('Saved players: 0. Draft players: 2.')
    await click('button', 'Save career')
    await text('Saved players: 2. Draft players: 2.')
    await click('button', 'Review match')
    await click('button', 'Confirm and play match')
    await text('Rally log (')
    await click('button', 'Save career')
    await text('Saved match')
    assert.equal(observed.filter(path => path.endsWith('/standalone-match/execute')).length, 3)
    assert.equal(observed.filter(path => path.endsWith('/standalone-match/save')).length, 2)
  } else if (phase === 'manual-reopen') {
    await click('a', 'Open ' + name)
    await text('Saved players: 2. Draft players: 2.')
    await text('Saved match')
    await text('Rally log (')
    assert.deepEqual(observed, [])
  } else if (phase === 'manual-recover') {
    await click('button', 'Review pending creation for ' + name)
    assert.deepEqual(observed, [], 'selecting the persisted review must not write')
    await click('button', 'Confirm career creation')
    await click('a', 'Open newly created career')
    await text('Saved players: 0. Draft players: 0.')
    assert.deepEqual(observed, ['/admin/gen2/runs/confirm'])
  } else if (['tour-qualification', 'tour-main', 'tour-reopen'].includes(phase)) {
    const execute = async action => {
      await click('button', 'Review: ' + action)
      await click('button', 'Execute tournament command')
      await text('Command executed in the Working Draft.')
    }
    const save = async week => {
      await click('button', 'Save tournament career')
      await text(`S1 · W${week} · Saved`)
    }
    if (phase === 'tour-qualification') {
      await fill('Run name', name)
      assert(await expr(() => {
        const input = document.getElementById('managed-gen2-profile')
        if (!input || input.disabled) return false
        input.value = 'synthetic-w52-w4-v1'
        input.dispatchEvent(new Event('change', {bubbles:true}))
        return true
      }))
      await click('button', 'Review career creation')
      await click('button', 'Confirm career creation')
      await click('a', 'Open newly created career')
      await text('S1 · W1 · Saved')
      await execute('Advance week')
      await save(2)
      await execute('Adopt ranked field and draw')
      await save(2)
      await execute('Advance week')
      await save(3)
      await execute('Advance week')
      await save(4)
      await text('Next slot 1 · Qualification')
      await execute('Play slot')
      await save(4)
      await text('Next slot 2 · Main draw')
    } else {
      await click('a', 'Open ' + name)
      if (phase === 'tour-main') {
        await text('Next slot 2 · Main draw')
        for (const n of [2, 3, 4]) {
          await text(`Next slot ${n} · Main draw`)
          await execute('Play slot')
        }
        await text('Played matches: 9')
        await save(4)
        await execute('Confirm tournament result')
        await save(4)
        await execute('Advance week')
        await save(5)
      }
      await text('S1 · W5 · Saved')
      await text('Saved ranking')
      await text('Tournament points')
      await text('Played matches: 9')
      await click('button', 'Load Saved revisions')
      await text('Saved HEAD')
      const head = await expr(() => [...document.querySelectorAll('p')].find(p =>
        p.textContent.startsWith('Saved revision '))?.querySelector('code')?.textContent)
      assert(head)
      await click('button', head)
      await text(head + ' · S1 · W5')
    }
  } else if (['tour-close-season', 'tour-season-reopen'].includes(phase)) {
    await click('a', 'Open ' + name)
    if (phase === 'tour-close-season') {
      await text('S1 · W52 · Saved')
      await click('button', 'Review: Transition season')
      await click('button', 'Execute tournament command')
      await text('S2 · W1 · Working Draft')
      await click('button', 'Save tournament career')
    }
    await text('S2 · W1 · Saved')
    await browser.until('Saved completed season S1', () => expr(() => {
      const title = [...document.querySelectorAll('h2,h3,h4')].find(
        node => node.textContent === 'Saved completed seasons')
      return Boolean(title?.closest('article')?.querySelector('li')?.textContent === 'S1')
    }), 20000)
    await text('Played matches: 9')
  } else {
    throw Error('Unsupported managed browser test phase')
  }
  assert(observed.every(path => path.startsWith('/admin/gen2/')), 'unexpected legacy write')
  if (['manual-create', 'manual-reopen'].includes(phase)) {
    const rallyLabel = await expr(() => [...document.querySelectorAll('summary')]
      .find(el => el.textContent.startsWith('Rally log'))?.textContent)
    assert(rallyLabel)
    await click('summary', rallyLabel)
    const rallies = await expr(() => [...document.querySelectorAll('details[open]')]
      .find(el => el.querySelector('summary')?.textContent.startsWith('Rally log'))
      ?.querySelectorAll('tbody tr').length)
    assert(rallies > 0 && rallyLabel.includes(`(${rallies})`))
  }
  const result = await expr(() => ({
    exact_path: location.pathname,
    saved: [...document.querySelectorAll('p')].find(p => p.textContent.startsWith('Saved revision'))?.querySelector('code')?.textContent,
    result: [...document.querySelectorAll('summary')].find(p => p.textContent.startsWith('Rally log'))?.textContent
      ?? [...document.querySelectorAll('p')].find(p => p.textContent.startsWith('Played matches:'))?.textContent
      ?? [...document.querySelectorAll('h2,h3,h4')].find(p => p.textContent.startsWith('Next slot 2'))?.textContent,
  }))
  assert.match(result.exact_path, /^\/admin\/gen2\/run-[a-f0-9]+\/branch-[a-f0-9]+$/)
  assert(result.saved && (result.result || phase === 'manual-recover'))
  console.log(JSON.stringify({...result, writes: observed.length}))
} finally {
  await browser.close()
}
