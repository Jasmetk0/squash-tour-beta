// Test the real built managed Admin on the same local origin as its API.
import assert from 'node:assert/strict'
import {launch} from './phase6-chrome.mjs'

const [origin, phase, selection] = process.argv.slice(2)
assert.match(origin ?? '', /^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}$/)
const name = phase.startsWith('tour-') ? 'Browser generated tour'
  : phase === 'manual-recover' ? 'Interrupted native creation' : 'Browser authored career'
const observed = []
const apiReads = []
let withdrawn
const browser = await launch((kind, data) => {
  if (kind === 'Network.requestWillBeSent' && data.request.method === 'POST') {
    observed.push(new URL(data.request.url).pathname)
  }
  if (kind === 'Network.requestWillBeSent' && data.request.method === 'GET'
      && ['Fetch','XHR'].includes(data.type)) apiReads.push(new URL(data.request.url).pathname)
})
try {
  const expr = (code, ...args) => browser.evaluate('(' + code.toString() + ')(' + args.map(x => JSON.stringify(x)).join(',') + ')')
  const text = value => browser.until(value, () => expr(value => document.body?.innerText.includes(value), value), 20000)
  const paragraph = value => browser.until(value, () => expr(value =>
    [...document.querySelectorAll('p')].some(node => node.textContent === value), value), 20000)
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
  const choose = (label, option) => browser.until(label + ': ' + option, () => expr((label, option) => {
    const field = [...document.querySelectorAll('label')].find(l => l.firstChild?.textContent.trim() === label)?.control
    const selected = [...(field?.options ?? [])].find(item => item.textContent.trim() === option)
    if (!selected || field.disabled || !field.checkVisibility()) return false
    field.value = selected.value
    field.dispatchEvent(new Event('change', {bubbles:true}))
    return true
  }, label, option), 20000)
  async function visit(path, expected = path) {
    await browser.navigate(origin + path)
    await browser.until('same-origin Admin', () => expr((url,path) =>
      location.origin === url && location.pathname + location.search === path && document.readyState === 'complete', origin, expected), 20000)
  }

  // Both ordinary entry paths on this managed origin must land in native UI.
  await visit('/admin/runs?managed_browser_setup=1', '/admin/gen2')
  await browser.until('native catalogue', () => expr(() => !!document.getElementById('managed-gen2-run-name')), 20000)
  await browser.rendered()
  await expr(() => localStorage.setItem('squash-engine-language-v1', 'en'))
  await visit('/admin/runs/new', '/admin/gen2')
  await text('New Gen II career')
  assert.equal(await expr(() => document.getElementById('new-run-name') !== null), false)
  assert.equal(await expr(() => [...document.querySelectorAll('a')].some(
    el => el.getAttribute('href') === '/admin/runs/new')), false)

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
    await paragraph('Saved match')
    assert.equal(observed.filter(path => path.endsWith('/standalone-match/execute')).length, 3)
    assert.equal(observed.filter(path => path.endsWith('/standalone-match/save')).length, 2)
  } else if (phase === 'manual-reopen') {
    await click('a', 'Open ' + name)
    await text('Saved players: 2. Draft players: 2.')
    await paragraph('Saved match')
    await text('Rally log (')
    assert.deepEqual(observed, [])
  } else if (phase === 'manual-roster-create' || phase === 'manual-roster-reopen') {
    async function play(a, b) {
      await choose('Player A', a + ' (CZE)')
      await choose('Player B', b + ' (CZE)')
      await click('button', 'Review match')
      await text(a + ' : ' + b + ' · Seed')
      await click('button', 'Confirm and play match')
      await text('Unsaved result')
      await click('button', 'Save career')
      await paragraph('Saved match')
    }
    if (phase === 'manual-roster-create') {
      await text('No native careers.')
      await fill('Run name', name)
      await click('button', 'Review career creation')
      await click('button', 'Confirm career creation')
      await click('a', 'Open newly created career')
      await text('Saved players: 0. Draft players: 0.')
      await addPlayer('Generated Alice')
      await addPlayer('Generated Bea')
      await addPlayer('Generated Cora')
      await click('button', 'Save career')
      await text('Saved players: 3. Draft players: 3.')
      await choose('Player A', 'Generated Alice (CZE)')
      await choose('Player B', 'Generated Alice (CZE)')
      await text('Choose two different players.')
      await play('Generated Alice', 'Generated Bea')
      await text('Saved matches: 1.')
      await click('button', 'Edit Generated Alice')
      await fill('Player name', 'Renamed Alice')
      await click('button', 'Review player change')
      await click('button', 'Confirm player change')
      await text('Renamed Alice (CZE)')
      await text('Save the Working Draft before playing another match.')
      await click('button', 'Save career')
      await text('Career saved.')
      await play('Renamed Alice', 'Generated Cora')
      assert.equal(observed.filter(path => path.endsWith('/standalone-match/execute')).length, 6)
      assert.equal(observed.filter(path => path.endsWith('/standalone-match/save')).length, 4)
    } else await click('a', 'Open ' + name)
    await text('Saved players: 3. Draft players: 3.')
    await text('Saved matches: 2.')
    await text('Generated Alice : Generated Bea')
    await text('Renamed Alice : Generated Cora')
    const before = observed.length
    await click('button', 'View match 1')
    await browser.until('old authoritative match details', () => expr(() => {
      const title = [...document.querySelectorAll('h2,h3,h4')].find(node => node.textContent === 'Match result')
      const detail = title?.closest('article')
      return Boolean(detail?.querySelector('caption')?.textContent === 'Generated Alice : Generated Bea'
        && detail.innerText.includes('Saved match'))
    }), 20000)
    assert.equal(observed.length, before, 'opening match history must not write')
    if (phase === 'manual-roster-reopen') assert.deepEqual(observed, [])
  } else if (['manual-fork','manual-fork-reopen','manual-restore','manual-restore-reopen'].includes(phase)) {
    await click('a', 'Open ' + name)
    const reviewActions = async () => {
      assert.match(selection ?? '', /^[A-Za-z0-9_-]{1,128}$/)
      await click('button', 'Load manual Saved revisions')
      await click('button', selection)
      await text('Selected Saved revision: ' + selection)
      assert.deepEqual(observed, [], 'history and selection never write')
    }
    if (phase === 'manual-fork') {
      await text('Saved matches: 2.')
      await reviewActions()
      await click('button','Prepare a manual Fork')
      await click('button','Review manual Fork')
      await text('The source Branch does not change.')
      await click('button','Confirm manual Fork')
      await click('a','Open the new manual Branch')
      await text('Saved players: 3. Draft players: 3.')
      await choose('Player A','Generated Bea (CZE)')
      await choose('Player B','Generated Cora (CZE)')
      await click('button','Review match')
      await click('button','Confirm and play match')
      await text('Unsaved result')
      await click('button','Save career')
      await paragraph('Saved match')
      await text('Saved matches: 1.')
      assert.equal(observed.filter(path => path.endsWith('/standalone-match/fork/execute')).length, 1)
    } else if (phase === 'manual-fork-reopen') {
      await click('a','Open Timeline 2')
      await text('Saved matches: 1.')
      await text('Generated Bea : Generated Cora')
      assert.deepEqual(observed,[])
    } else if (phase === 'manual-restore') {
      await text('Saved matches: 2.')
      await reviewActions()
      await click('button','Review manual Restore')
      await text('Restore creates a new Saved revision and preserves the previous history.')
      assert.deepEqual(observed,[])
      await click('button','Confirm manual Restore')
      await paragraph('Manual career restored. Previous history was preserved.')
      await text('Saved matches: 1.')
      await text('Generated Alice : Generated Bea')
      assert.equal(observed.length,1)
      assert(observed[0].endsWith('/restore'))
    } else {
      await text('Saved matches: 1.')
      await text('Generated Alice : Generated Bea')
      assert.deepEqual(observed,[])
    }
  } else if (phase === 'manual-recover') {
    await click('button', 'Review pending creation for ' + name)
    assert.deepEqual(observed, [], 'selecting the persisted review must not write')
    await click('button', 'Confirm career creation')
    await click('a', 'Open newly created career')
    await text('Saved players: 0. Draft players: 0.')
    assert.deepEqual(observed, ['/admin/gen2/runs/confirm'])
  } else if (phase === 'tour-entry-history') {
    await click('a', 'Open ' + name)
    await text('S1 · W9 · Saved')
    await click('button', 'Load Saved revisions')
    await click('button', selection)
    await text(selection + ' · S1 · W3')
    await click('button', 'Published Entry lists')
    await browser.until('exact historical publication, not later Editions', () => expr(() => {
      const area = document.querySelector('[aria-label="Saved sporting history"]')
      const row = area?.querySelector('li')
      return row?.textContent.includes('Generated native portfolio A')
        && row.textContent.includes('Entry slot 1')
        && !area.textContent.includes('Generated native portfolio B')
    }), 20000)
    await click('button', 'Published applicants')
    await text('Published after slot 1 · S1 · W3')
    await text('Provisional application')
    await text('Applied in Main Entry window')
    assert.deepEqual(observed, [])
  } else if (['tour-atp-create', 'tour-atp-reopen', 'tour-atp-copy', 'tour-atp-copy-reopen'].includes(phase)) {
    const copy = phase.startsWith('tour-atp-copy')
    if (phase === 'tour-atp-create') {
      await text('No native careers.')
      await fill('Run name', name)
      const chronological = selection === 'synthetic-w52-atp-two-seasons-chronological-v1'
      await choose('Career configuration', chronological
        ? 'ATP Earth · W52 · 2 synthetic seasons (chronological)' : 'ATP Earth · W52 · 2 seasons (synthetic)')
      await click('button', 'Review career creation')
      await text('Two 52-week seasons')
      if (chronological) await text('Completed events are archived in calendar order.')
      await click('summary', 'Qualification weeks and Main draw sizes')
      await text('S2 W50 · Main 128')
      await text('Main seeds 32 · Main BYEs 0 · Wild cards (Main / Q) 8 / 8')
      await text('Main seeds 2 · Main BYEs 2 · Wild cards (Main / Q) 0 / 0')
      await text('Entry decision slots per week 2 · Main champion points 111')
      await text('Main entry S1 W51 – S1 W52 · Qualification closes S2 W01')
      await text('Ranking publication S1 W52 · Draw S2 W03')
      await text('Qualification S2 W50 (192 places, advancing 24) · Main draw S2 W51 – S2 W52')
      assert.deepEqual(observed, ['/admin/gen2/runs/preview'])
      await click('button', 'Confirm career creation')
      await click('a', 'Open newly created career')
    } else await click('a', 'Open ' + (copy ? 'ATP W52 Copy' : name))
    await text('Reviewed automatic Editions')
    assert(await expr(() => !document.body.innerText.includes('Adopt ranked field and draw')))
    assert.deepEqual(await expr(() => [...document.querySelectorAll('#portable-export-mode option')]
      .map(option => option.value)), ['full_run', 'custom_branches'])
    if (copy) {
      const path = await expr(() => location.pathname)
      assert.match(path, /^\/admin\/gen2\/run-copy-[a-f0-9]+\/branch-[a-f0-9]+$/)
      assert.equal(await expr(() => [...document.querySelectorAll('a')].find(
        link => link.innerText === 'Open Saved career in Viewer')?.pathname), '/viewer/gen2/runs/' + path.split('/')[3])
    }
    if (!phase.endsWith('reopen')) {
      for (const action of ['Schedule reviewed portfolio Editions', 'Advance week']) {
        await click('button', 'Review: ' + action)
        await click('button', 'Execute tournament command')
        await text('Command executed in the Working Draft.')
        await click('button', 'Save tournament career')
        await text(action === 'Advance week' ? 'S1 · W2 · Saved' : 'S1 · W1 · Saved')
      }
      if (copy) {
        assert.equal(observed.length, 6)
        assert(observed.every(path => path.startsWith('/admin/gen2/runs/run-copy-')))
      }
    }
    await text('S1 · W2 · Saved')
    await choose('Selected Edition', 'S2 W50 · Main 128')
    await browser.until('ten scheduled events and the selected second-season finale', () => expr(() =>
      [...document.querySelectorAll('select')].some(control =>
        control.options.length === 10 && control.value === 'synthetic-large-1-4')), 20000)
    assert(await expr(() => !document.body.innerText.includes('Played matches:')))
    if (phase.endsWith('reopen')) assert.deepEqual(observed, [])
  } else if (['tour-entry-availability', 'tour-entry-portfolio-create', 'tour-entry-portfolio', 'tour-entry-portfolio-reopen'].includes(phase)) {
    const availability = phase === 'tour-entry-availability'
    const execute = async action => {
      await click('button', 'Review: ' + action)
      await click('button', 'Execute tournament command')
      await text('Command executed in the Working Draft.')
    }
    const save = async week => {
      await click('button', 'Save tournament career')
      await text(`S1 · W${week} · Saved`)
      await browser.until('Saved Tour controls ready', () => expr(() =>
        [...document.querySelectorAll('button')].some(el => !el.disabled && el.textContent.trim() === 'Reload tournament state')), 20000)
    }
    if (availability || phase === 'tour-entry-portfolio-create') {
      await text('No native careers.')
      await fill('Run name', name)
      await choose('Career configuration', availability ? 'Synthetic W52 · same-venue scheduling conflict demo'
        : 'Synthetic W52 automatic two-Edition Entry portfolio')
      await click('button', 'Review career creation')
      assert.equal(observed.filter(path => path.endsWith('/confirm')).length, 0)
      await click('button', 'Confirm career creation')
      await click('a', 'Open newly created career')
      assert.deepEqual(observed, ['/admin/gen2/runs/preview', '/admin/gen2/runs/confirm'])
    } else await click('a', 'Open ' + name)
    await text('Reviewed automatic Editions')
    if (!phase.endsWith('reopen')) {
      assert(await expr(() => !document.body.innerText.includes('Adopt ranked field and draw')))
      for (let week = 1; week <= (availability ? 8 : 9); week++) {
        await text(`S1 · W${week} · Saved`)
        for (let step = 0; step < 16; step++) {
          const action = await expr(() => [...document.querySelectorAll('button')]
            .find(el => !el.disabled &&
              /^Review: (Schedule reviewed portfolio Editions|Process portfolio applications|Draw the portfolio Edition|Play slot)/.test(el.textContent.trim()))
            ?.textContent.trim().slice('Review: '.length))
          if (!action) break
          await execute(action)
          await save(week)
          assert(step < 15, 'bounded GUI scenario must drain supported work within its week')
        }
        if (availability && (week === 5 || week === 6)) {
          await text('Saved Entry warnings')
          await text(week === 5 ? 'potential scheduling overlap · Main cutoff' : 'potential scheduling overlap · Final Commitment')
          await text('A potential conflict does not block entry. No tournament was prioritized and no sanction was applied.')
        }
        if (week === 9) for (const edition of ['A','B']) {
          await choose('Selected Edition', 'Generated native portfolio ' + edition)
          await text('Played matches: 6')
          await execute('Confirm tournament result')
          await save(week)
        }
        await execute('Advance week')
        await save(week + 1)
      }
    }
    if (availability) {
      await text('S1 · W9 · Saved')
      await browser.until('actual slot conflict blocks Play without choosing an Edition', () => expr(() => {
        const conflicts = document.querySelector('[aria-label="Slot conflicts"]')
        const play = [...document.querySelectorAll('button')].find(el => el.textContent.trim() === 'Review: Play slot')
        return !!conflicts?.querySelector('li') && play?.disabled
      }), 20000)
    } else {
      await text('S1 · W10 · Saved')
      await text('Saved ranking')
      for (const edition of ['A','B']) {
        await choose('Selected Edition', 'Generated native portfolio ' + edition)
        await text('Played matches: 6')
        await text('Tournament points')
      }
    }
    if (phase.endsWith('reopen')) assert.deepEqual(observed, [])
  } else if (['tour-auto-entry-defer', 'tour-auto-entry', 'tour-auto-entry-reopen', 'tour-auto-withdraw', 'tour-auto-withdraw-reopen'].includes(phase)) {
    const execute = async action => {
      await click('button', 'Review: ' + action)
      await click('button', 'Execute tournament command')
      await text('Command executed in the Working Draft.')
    }
    const save = async week => {
      await click('button', 'Save tournament career')
      await text(`S1 · W${week} · Saved`)
    }
    const advance = async week => { await execute('Advance week'); await save(week) }
    const note = 'Future tournament'
    const saveIdea = async () => {
      await click('button', 'Review internal draft')
      await text('Required input · week')
      await click('button', 'Confirm internal draft')
      await click('button', 'Save internal draft')
      await text('Internal Edition Draft saved.')
    }
    if (phase === 'tour-auto-entry-defer' || phase === 'tour-auto-withdraw') {
      await fill('Run name', name)
      await choose('Career configuration', 'Synthetic W52 automatic Entry · reviewed Edition')
      await click('button', 'Review career creation')
      await click('button', 'Confirm career creation')
      await click('a', 'Open newly created career')
      await text('S1 · W1 · Saved')
    } else await click('a', 'Open ' + name)
    if (phase === 'tour-auto-entry-defer') {
      await click('button', 'Set up an Edition later')
      await text('Saved internal drafts: 0. Working: 0.')
      await browser.until('focus new Draft name', () => expr(() =>
        document.activeElement?.labels?.[0]?.textContent.trim() === 'Draft name'), 20000)
      await fill('Draft identifier', 'synthetic-future-tournament')
      await fill('Draft name', note)
      await saveIdea()
      await text('Saved internal drafts: 1. Working: 1.')
      assert.deepEqual(observed.slice(-3).map(path=>path.split('/').at(-1)), ['preview','execute','save'])
    }
    if (phase === 'tour-auto-entry') {
      await text('S1 · W1 · Saved')
      await click('button', 'Open internal Edition Drafts')
      await text(note + ' · Saved')
      assert.deepEqual(observed, [], 'browsing a Saved draft does not issue commands')
      await click('button', 'Repair seed · ' + note)
      await browser.until('focus the missing Seed', () => expr(() =>
        document.activeElement?.labels?.[0]?.textContent.trim() === 'Seed'), 20000)
      await fill('Seed', '41')
      await saveIdea()
    }
    if (['tour-auto-entry','tour-auto-withdraw'].includes(phase)) {
      await text('The engine decides applications; Admin reviews the action without selecting players.')
      assert(await expr(() => !document.body.innerText.includes('Adopt ranked field and draw')))
      await execute('Schedule the reviewed Edition')
      await save(1)
      await advance(2)
      const announcement = await expr(async () => {
        const [,,run,branch] = location.pathname.split('/').filter(Boolean)
        const response = await fetch('/admin/gen2/runs/' + run + '/branches/' + branch + '/calendar-tour')
        if (!response.ok) return null
        return (await response.json()).state.transitions.at(-1)?.public_event?.announced_edition_ids
      })
      assert.deepEqual(announcement, ['synthetic-automatic-entry'], 'the W2 transition publishes the reviewed Edition')
      for (const week of [3,4]) await advance(week)
      await execute('Process Main applications')
      await save(4)
      await advance(5)
      await execute('Process Qualification applications')
      await save(5)
      assert(!await expr(() => document.body.innerText.includes('Record a withdrawal before the draw')))
      await advance(6)
      if (phase === 'tour-auto-withdraw') {
        await click('summary', 'Record a withdrawal before the draw')
        withdrawn = await expr(async () => {
          const [,,run,branch] = location.pathname.split('/').filter(Boolean)
          const res = await fetch('/admin/gen2/runs/' + run + '/branches/' + branch + '/calendar-tour')
          if (!res.ok) return null
          const v = await res.json()
          const option = v.pre_draw_withdrawal_options?.candidates.find(row => row.field === 'main')
          return option && v.players.find(row => row.player_id === option.player_id)
        })
        assert(withdrawn?.player_id)
        const buttonDisabled = () => expr(() => [...document.querySelectorAll('button')]
          .find(button => button.textContent.trim() === 'Review withdrawal')?.disabled)
        assert(await buttonDisabled(), 'no unnamed or reasonless withdrawal')
        await click('label', withdrawn.name + ' · Main')
        assert(await buttonDisabled(), 'selecting an applicant does not invent a reason')
        await choose('Withdrawal reason for all selected players', 'Illness')
        const before = observed.length
        await click('button', 'Review withdrawal')
        await text('Withdrawal before the draw: ' + withdrawn.name + ' · Illness')
        await text('Confirming the withdrawal does not save the career or make the draw.')
        assert.deepEqual(observed.slice(before).map(path=>path.split('/').at(-1)), ['preview'])
        await click('button', 'Execute tournament command')
        await text('S1 · W6 · Working Draft')
        assert.deepEqual(observed.slice(before).map(path=>path.split('/').at(-1)), ['preview','execute'])
        await save(6)
        assert.deepEqual(observed.slice(before).map(path=>path.split('/').at(-1)), ['preview','execute','save'])
        assert(!await expr(() => document.body.innerText.includes('Record a withdrawal before the draw')))
      }
      await execute('Draw from verified applications')
      await save(6)
      await advance(7)
      for (const slot of [1,2,3,4]) {
        await text('Next slot ' + slot)
        await execute('Play slot')
      }
      await save(7)
      await execute('Confirm tournament result')
      await save(7)
      await advance(8)
    }
    if (phase !== 'tour-auto-entry-defer') {
      await text('S1 · W8 · Saved')
      await text('Saved ranking')
      await text('Played matches: 6')
    }
    if (phase === 'tour-auto-entry-reopen') {
      await click('button', 'Open internal Edition Drafts')
      await text(note + ' · Saved')
      assert.deepEqual(observed, [])
    }
    if (phase === 'tour-auto-withdraw-reopen') {
      assert(!await expr(() => document.body.innerText.includes('Record a withdrawal before the draw')))
      assert.deepEqual(observed, [])
    }
  } else if (['tour-campaign', 'tour-campaign-reopen', 'tour-calendar', 'tour-calendar-reopen'].includes(phase)) {
    const execute = async action => {
      await click('button', 'Review: ' + action)
      await click('button', 'Execute tournament command')
      await text('Command executed in the Working Draft.')
    }
    const save = async week => {
      await click('button', 'Save tournament career')
      await text(`S1 · W${week} · Saved`)
    }
    const advance = async week => { await execute('Advance week'); await save(week) }
    const chooseEdition = (w, side, main = w) =>
      choose('Selected Edition', `Generated W${w} ${side} · Q W${w} · Main W${main}`)
    const enter = async (window, side, review, main) => {
      await chooseEdition(window, side, main)
      await text('0 / 7')
      const names = await expr(() => [...document.querySelectorAll('fieldset input[type=checkbox]')]
        .map(row => row.closest('label').textContent.trim()))
      assert(names.length >= 7)
      for (let index = 0; index < 7; index++) {
        assert(await expr(i => {
          const field = document.querySelectorAll('fieldset input[type=checkbox]')[i]
          if (!field || field.disabled || field.checked) return false
          field.click()
          return true
        }, index))
      }
      await text('7 / 7')
      await execute('Adopt ranked field and draw')
      await save(review)
      return names.slice(0,7)
    }
    const calendar = phase.startsWith('tour-calendar')
    const firstWeek = calendar ? 5 : 4
    const secondWeek = calendar ? 10 : 8
    if (!phase.endsWith('reopen')) {
      if (calendar) {
        await choose('Career configuration', 'Compose a reviewed calendar')
        await fill('Qualification week 1', String(firstWeek))
        await click('button', 'Set up later')
        await text('Draft kept in this tab. No career or tournaments were created.')
        assert.deepEqual(observed, [])
        await visit('/admin/gen2')
        await browser.until('private draft restored', () => expr(expected =>
          document.querySelector('#managed-plan-week-0')?.value === expected, String(firstWeek)), 20000)
        await text('No native careers.')
        await fill('Qualification week 2', String(secondWeek))
      } else {
        await choose('Career configuration', 'Synthetic W52 reviewed campaign · four Editions')
      }
      await fill('Run name', name)
      await click('button', 'Review career creation')
      await text('shared-qualification.v1')
      await click('button', 'Confirm career creation')
      await click('a', 'Open newly created career')
      await text('S1 · W1 · Saved')
      for (let week = 2; week <= firstWeek - 2; week++) await advance(week)
      const first = await enter(firstWeek,'A',firstWeek - 2)
      const second = await enter(firstWeek,'B',firstWeek - 2)
      assert(first.every(player => !second.includes(player)))
      await advance(firstWeek - 1)
      await advance(firstWeek)
      for (const n of [1,2,3,4]) {
        await text('Next slot ' + n)
        await execute('Play slot')
      }
      await save(firstWeek)
      for (const side of ['A','B']) {
        await chooseEdition(firstWeek,side)
        await text('Played matches: 6')
        await execute('Confirm tournament result')
        await save(firstWeek)
      }
      for (let week = firstWeek + 1; week <= secondWeek - 2; week++) await advance(week)
      const third = await enter(secondWeek,'A',secondWeek - 2)
      const fourth = await enter(secondWeek,'B',secondWeek - 2,secondWeek + 1)
      assert(third.every(player => !fourth.includes(player)))
      await advance(secondWeek - 1)
      await advance(secondWeek)
      for (const n of [1,2,3,4]) {
        await text('Next slot ' + n)
        await execute('Play slot')
      }
      await save(secondWeek)
      await chooseEdition(secondWeek,'A')
      await execute('Confirm tournament result')
      await save(secondWeek)
      await advance(secondWeek + 1)
      await chooseEdition(secondWeek,'B',secondWeek + 1)
      for (const n of [3,4]) {
        await text('Next slot ' + n)
        await execute('Play slot')
      }
      await save(secondWeek + 1)
      await text('Played matches: 6')
      await execute('Confirm tournament result')
      await save(secondWeek + 1)
      await advance(secondWeek + 2)
    } else await click('a', 'Open ' + name)
    await text(`S1 · W${secondWeek + 2} · Saved`)
    await chooseEdition(secondWeek,'B',secondWeek + 1)
    await text('Saved ranking')
    await text('Played matches: 6')
    if (phase.endsWith('reopen')) assert.deepEqual(observed, [])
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
      await click('button', 'Load Saved ranking')
      await text('Historical Official ranking')
      if (phase === 'tour-reopen') {
        await browser.until('open first published ranking points breakdown', () => expr(() => {
          const top = document.querySelector('[aria-label="Saved sporting history"] tbody tr button')
          if (!top || top.disabled || Number(top.textContent) <= 0) return false
          top.click()
          return true
        }), 20000)
        await browser.until('Saved counted tournament points', () => expr(() => {
          const section = document.querySelector('[aria-label="Counted points breakdown"]')
          return section?.querySelector('li')?.textContent?.includes('synthetic-neutral-w52')
            && section.querySelector('li').textContent.includes('Qualifying:')
            && section.querySelector('li').textContent.includes('Main draw:')
        }), 20000)
        await click('button', 'Saved tournaments')
        await click('button', 'Confirmed matches')
        await browser.until('nine Saved matches', () => expr(() => {
          const history = document.querySelector('[aria-label="Saved sporting history"]')
          return history?.querySelectorAll('li').length === 9 && history?.querySelector('h4')?.textContent === 'Confirmed matches'
        }), 20000)
        assert.equal(await expr(() => {
          const history = document.querySelector('[aria-label="Saved sporting history"]')
          const selected = [...history.querySelectorAll('input[type="checkbox"]')].slice(0,2)
          selected.forEach(input => input.click())
          return selected.length
        }), 2)
        await click('button', 'Load selected match details (2/8)')
        await browser.until('two bounded Saved rally pages', () => expr(() => {
          const history = document.querySelector('[aria-label="Saved sporting history"]')
          const pages = [...history.querySelectorAll('article table')]
          return pages.length === 2 && pages.every(table => {
            const rows = table.querySelectorAll('tbody tr')
            const games = table.closest('article').querySelectorAll('ul[aria-label="Game scores"] li')
            return table.querySelector('caption')?.textContent?.startsWith('Saved match rallies')
              && games.length > 0 && games[0].textContent.startsWith('Game 1:')
              && rows.length > 0 && rows.length <= 50 && rows[0].cells[0].textContent === '1'
          })
        }), 20000)
        await click('button', 'Saved tournaments')
        await click('button', 'Confirmed results and points')
        await browser.until('Saved title', () => expr(() => {
          const history = document.querySelector('[aria-label="Saved sporting history"]')
          return [...history?.querySelectorAll('li') ?? []].some(li => li.textContent.includes('champion'))
        }), 20000)
        await click('button', 'Saved ranking publications')
        await click('button', 'S1 · W4')
        await browser.until('W4 signed ranking, not W5', () => expr(() => {
          const history = document.querySelector('[aria-label="Saved sporting history"]')
          return history?.querySelector('h4')?.textContent === 'Historical Official ranking'
            && [...history.querySelectorAll('p')].some(p => p.textContent === 'S1 · W4')
            && history.querySelectorAll('tbody tr').length > 0
            && [...history.querySelectorAll('tbody tr')].every(tr => tr.lastElementChild.textContent === '0')
        }), 20000)
        await browser.until('open earlier ranking points breakdown', () => expr(() => {
          const top = document.querySelector('[aria-label="Saved sporting history"] tbody tr button')
          if (!top || top.disabled || top.textContent !== '0') return false
          top.click()
          return true
        }), 20000)
        await text('No tournaments counted in this publication.')
        assert.deepEqual(observed, [], 'browsing a selected sporting history revision must not write')
      }
    }
  } else if (phase === 'tour-fork' || phase === 'tour-fork-reopen') {
    await click('a', 'Open ' + name)
    await text('S1 · W5 · Saved')
    await paragraph('Played matches: 9')
    if (phase === 'tour-fork') {
      assert.match(selection ?? '', /^[A-Za-z0-9_-]{1,128}$/)
      await click('button', 'Load Saved revisions')
      await text('Saved HEAD')
      await click('button', selection)
      await click('button', 'Prepare a Fork from this revision')
      await text('The source Branch and Viewer stay unchanged.')
      assert.deepEqual(observed, [], 'selecting the revision and preparing the name must not write')
      await click('button', 'Review Fork')
      await paragraph('New Branch: Timeline 2')
      assert.equal(observed.length, 1)
      assert(observed[0].endsWith('/calendar-tour/fork/preview'))
      await click('button', 'Confirm Fork')
      await paragraph('The new Branch was saved. The source Branch did not change.')
      await text('S1 · W5 · Saved')
      assert.equal(observed.length, 2)
      assert(observed[1].endsWith('/calendar-tour/fork/execute'))
      await click('a', 'Open newly created Branch')
      await text('S1 · W4 · Saved')
      await text('Next slot 2 · Main draw')
      await click('button', 'Review: Play slot')
      await click('button', 'Execute tournament command')
      await text('S1 · W4 · Working Draft')
      await click('button', 'Save tournament career')
    } else await click('a', 'Open Timeline 2')
    await text('S1 · W4 · Saved')
    await text('Next slot 3 · Main draw')
    // This edition is still in progress; the completed-edition evidence
    // table is intentionally absent. The caller verifies the exact signed matches.
    if (phase === 'tour-fork-reopen') assert.deepEqual(observed, [])
  } else if (phase === 'tour-restore' || phase === 'tour-restore-reopen') {
    await click('a', 'Open ' + name)
    if (phase === 'tour-restore') {
      assert.match(selection ?? '', /^[A-Za-z0-9_-]{1,128}$/)
      await click('button', 'Load Saved revisions')
      await text('Saved HEAD')
      // A completed W52/S2 history can already exceed one 50-row page.
      // Look through actual authenticated pages without changing the branch.
      for (let page = 0; page < 5; page++) {
        const maySelect = await expr(target => [...document.querySelectorAll('button')]
          .some(button => button.textContent.trim() === target), selection)
        if (maySelect) break
        const before = await expr(() => document.querySelectorAll('article li button').length)
        await click('button', 'Load earlier revisions')
        await browser.until('older Saved revision list', () => expr(count =>
          document.querySelectorAll('article li button').length > count, before), 20000)
      }
      await click('button', selection)
      await click('button', 'Review Restore')
      await text('Confirmation changes this Branch’s current state.')
      assert.deepEqual(observed, [], 'history and Restore preview must be read-only')
      await click('button', 'Confirm Restore of this Branch')
      await text('Restore created a new Saved revision. The previous history is preserved.')
      assert.equal(observed.length, 1)
      assert(observed[0].endsWith('/calendar-tour/saved-revisions/' + selection + '/restore'))
    } else assert.deepEqual(observed, [])
    await text('S1 · W4 · Saved')
    await text('Next slot 2 · Main draw')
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
  assert(apiReads.length > 0 && apiReads.every(path => path.startsWith('/admin/gen2/') || path.startsWith('/viewer/gen2/')),
    'unexpected legacy API reads: ' + JSON.stringify(apiReads))
  if (['manual-create', 'manual-reopen', 'manual-roster-create', 'manual-roster-reopen'].includes(phase)) {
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
      ?? [...document.querySelectorAll('h2,h3,h4')].find(p => /^Next slot [1-9]/.test(p.textContent))?.textContent,
  }))
  assert.match(result.exact_path, phase.startsWith('tour-atp-copy')
    ? /^\/admin\/gen2\/run-copy-[a-f0-9]+\/branch-[a-f0-9]+$/
    : /^\/admin\/gen2\/run-[a-f0-9]+\/(?:branch|fork|manual-branch)-[a-f0-9]+$/)
  if (withdrawn) result.withdrawn = withdrawn.player_id
  assert(result.saved && (result.result || ['manual-recover','tour-auto-entry-defer','tour-atp-create','tour-atp-reopen',
    'tour-atp-copy','tour-atp-copy-reopen'].includes(phase)))
  console.log(JSON.stringify({...result, writes: observed.length}))
} finally {
  await browser.close()
}
