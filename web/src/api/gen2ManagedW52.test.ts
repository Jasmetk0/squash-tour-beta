import {afterEach, describe, expect, it, vi} from 'vitest'

import {readW52Review, runWeek} from './gen2W52Review'
import {atpSeasonId, chronologicalSeasonId, managedCapability, readImportedW52, readW52Season} from './gen2Managed'

const ids = [
  'synthetic-large-0-1', 'synthetic-padded-0', 'synthetic-large-0-2', 'synthetic-large-0-3', 'synthetic-large-0-4',
  'synthetic-large-1-1', 'synthetic-padded-1', 'synthetic-large-1-2', 'synthetic-large-1-3', 'synthetic-large-1-4',
]
const labels = [
  'S1 W09 · Main 128', 'S1 W15 · Main 6', 'S1 W20 · Main 128', 'S1 W33 · Main 128', 'S1 W50 · Main 128',
  'S2 W04 · Main 128', 'S2 W15 · Main 6', 'S2 W20 · Main 128', 'S2 W33 · Main 128', 'S2 W50 · Main 128',
]
const fixture = {
  id: atpSeasonId, label: 'Synthetic W52', kind: 'tour', edition_id: 'entry-portfolio',
  source_fingerprint: '6daba78f03543e241799c58c0058cf25df75461c30cabf286620c6213f667b77',
  auto_entry: true, entry_portfolio: true,
  edition_portfolio: ids.map((edition_id, index) => ({edition_id, label: labels[index]})),
}

const ordered = {...fixture, id: chronologicalSeasonId,
  source_fingerprint: '06338953e9ffcf1b40f263d6e1973e108953a22560e4224fcc9edf2e031696d4'}

describe('server-owned synthetic W52 package', () => {
  it('only enables automatic Entry for the exact portfolio', () => {
    const profile = readW52Season(fixture)
    expect(profile.auto_entry).toBe(true)
    expect(profile.entry_count).toBe(0)
    expect(profile.entryPortfolio?.map(row => row.edition_id)).toEqual(ids)
  })
  it.each(['S9 W99 · Main 900', 'S1 W09 · Main 6', 'S2 W09 · Main 128'])(
    'rejects a changed label on the original label-only response %j', label => {
      const edition_portfolio = fixture.edition_portfolio.map((member, index) => index ? member : {...member, label})
      expect(() => readW52Season({...fixture, edition_portfolio})).toThrow('Inconsistent W52 review label')
    },
  )
  it.each([
    {id: 'foreign'}, {source_fingerprint: '1'.repeat(64)}, {auto_entry: false},
    {edition_portfolio: fixture.edition_portfolio.slice(1)},
    {edition_portfolio: [...fixture.edition_portfolio].reverse()},
    {edition_portfolio: Array(10).fill(fixture.edition_portfolio[0])},
  ])('rejects a changed profile', patch => {
    expect(() => readW52Season({...fixture, ...patch})).toThrow()
  })
})

describe('W52 controls for imported careers', () => {
  const binding = {schema_version:'managed_w52_binding.v1', profile_id:atpSeasonId,
    source_fingerprint:fixture.source_fingerprint, status:'ready'}
  const calendar = {schema_version:'run_calendar.v1', weeks_per_year:52, season_start_year_week:1,
    start_year:2030, season_count:3}
  it('binds renamed careers to their own archive order and rejects crossed pins', () => {
    const next = {...binding, profile_id: ordered.id, source_fingerprint: ordered.source_fingerprint}
    expect(readImportedW52(next, calendar, [])).toEqual({status: 'ready', profileId: ordered.id})
    expect(readImportedW52({...next, status: 'unreviewed_generation'}, calendar, [])).toBe('unreviewed_generation')
    for (const [profile, other] of [[fixture, ordered], [ordered, fixture]]) {
      expect(() => readW52Season({...profile, source_fingerprint: other.source_fingerprint})).toThrow()
      expect(() => readImportedW52({...binding, profile_id: profile.id,
        source_fingerprint: other.source_fingerprint}, calendar, ids)).toThrow()
    }
  })
  it('distinguishes an empty schedule, an absent binding, and a Compact base', () => {
    expect(readImportedW52(binding, calendar, [])).toBe('ready')
    expect(readImportedW52(undefined, calendar, ids)).toBeUndefined()
    expect(readImportedW52({...binding, status:'saved_ancestry_required'}, calendar, []))
      .toBe('saved_ancestry_required')
    expect(readImportedW52({...binding, status:'unreviewed_generation'}, calendar, []))
      .toBe('unreviewed_generation')
  })
  it.each([
    {schema_version:'v2'}, {profile_id:'foreign'}, {source_fingerprint:'0'.repeat(64)}, {status:'unchecked'},
  ])('rejects a foreign binding %j', difference => {
    expect(() => readImportedW52({...binding,...difference}, calendar, ids)).toThrow('Imported W52 provenance')
  })
  it('requires an authenticated portfolio and the exact clock', () => {
    expect(() => readImportedW52(binding, calendar)).toThrow()
    expect(() => readImportedW52(binding, calendar, [ids[0], 'synthetic-large-8-4'])).toThrow()
    for (const change of [{weeks_per_year:61}, {season_start_year_week:2}, {season_count:2}, {start_year:2000}]) {
      expect(() => readImportedW52(binding, {...calendar, ...change}, ids)).toThrow()
    }
  })
})

describe('optional W52 discovery', () => {
  afterEach(() => { vi.unstubAllGlobals() })

  const portfolio = {...fixture, id: 'existing-portfolio', edition_portfolio: fixture.edition_portfolio.slice(0, 2)}
  const manual = {kind: 'manual', label: 'Empty', id: 'manual-v1'}

  it('does not probe an unrelated manual-only catalogue', async () => {
    const get = vi.fn().mockResolvedValueOnce(Response.json({enabled: true, profiles: [manual]}))
    vi.stubGlobal('fetch', get)
    expect(await managedCapability()).toMatchObject({profiles: [manual]})
    expect(get).toHaveBeenCalledTimes(1)
  })

  function serve(profile: Response | (() => Response)) {
    const catalogue = {enabled: true, profiles: [manual, portfolio]}
    const get = vi.fn().mockResolvedValueOnce(Response.json(catalogue))
      .mockImplementationOnce(async () => typeof profile === 'function' ? profile() : profile)
    vi.stubGlobal('fetch', get)
    return get
  }

  it('preserves the default on a server without the opt-in recipe', async () => {
    const get = serve(new Response(null, {status: 404}))
    expect((await managedCapability())?.profiles.map(p => p.id)).toEqual(['manual-v1', portfolio.id])
    expect(get).toHaveBeenLastCalledWith('/admin/gen2/profiles/' + atpSeasonId,
      expect.objectContaining({method: 'GET', credentials: 'same-origin'}))
  })

  it.each([() => new Response(null, {status: 503}),
    () => Response.json({...fixture, source_fingerprint: '0'.repeat(64)}),
    () => Response.json({...fixture, edition_portfolio: []}),
    () => Response.json({...fixture, edition_portfolio: fixture.edition_portfolio.map((member, index) =>
      index === 9 ? {...member, label: 'S2 W52 · Main 6'} : member,
    )}),
  ])('isolates an unavailable or stale W52 recipe from unrelated careers', async response => {
    serve(response())
    expect((await managedCapability())?.profiles.map(p => p.id)).toEqual(['manual-v1', portfolio.id])
  })

  it('propagates cancellation instead of reporting an absent season', async () => {
    const controller = new AbortController()
    serve(() => {
      controller.abort()
      throw new DOMException('Aborted', 'AbortError')
    })
    await expect(managedCapability(controller.signal)).rejects.toMatchObject({name: 'AbortError'})
  })

  it.each([fixture, {id: atpSeasonId, kind: 'manual', label: 'Wrong kind'}, {id: atpSeasonId}])(
    'isolates a reserved W52 id in the main catalogue and keeps other options', async misplaced => {
      const portable_archives = {full_run: true, custom_branches: false, compact_snapshot: true}
      const get = vi.fn().mockResolvedValueOnce(Response.json({
        enabled: true, profiles: [manual, misplaced, portfolio], portable_archives,
      }))
      vi.stubGlobal('fetch', get)
      const capability = await managedCapability()
      expect(capability?.profiles.map(p => p.id)).toEqual([manual.id, portfolio.id])
      expect(capability?.portable_archives).toEqual(portable_archives)
      expect(get).toHaveBeenCalledTimes(1)
    },
  )

  it.each([[manual, manual], [manual, fixture, fixture]].map(profiles => ({profiles})))(
    'still rejects duplicate catalogue identities', async ({profiles}) => {
      vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(Response.json({enabled: true, profiles})))
      expect(await managedCapability()).toBeNull()
    },
  )

  it('does not append a response delivered after cancellation', async () => {
    const controller = new AbortController()
    serve(() => {
      controller.abort()
      return Response.json(fixture)
    })
    await expect(managedCapability(controller.signal)).rejects.toMatchObject({name: 'AbortError'})
  })

  it('does not probe W52 after cancellation during the catalogue read', async () => {
    const controller = new AbortController()
    const get = vi.fn().mockImplementationOnce(async () => {
      controller.abort()
      return Response.json({enabled: true, profiles: [manual, portfolio]})
    })
    vi.stubGlobal('fetch', get)
    await expect(managedCapability(controller.signal)).rejects.toMatchObject({name: 'AbortError'})
    expect(get).toHaveBeenCalledTimes(1)
  })

  it.each([true, false])('appends the advertised option only from its own endpoint (crossed=%s)', crossed => {
    const get = vi.fn().mockResolvedValueOnce(Response.json({
      enabled: true, profiles: [manual, portfolio], w52_chronological_profile: ordered.id,
    })).mockResolvedValueOnce(Response.json(fixture)).mockResolvedValueOnce(Response.json(crossed ? fixture : ordered))
    vi.stubGlobal('fetch', get)
    return managedCapability().then(result => {
      expect(get.mock.calls[2][0]).toBe('/admin/gen2/profiles/' + ordered.id)
      expect(result?.profiles.map(p => p.id)).toEqual([manual.id, portfolio.id, fixture.id, ...(crossed ? [] : [ordered.id])])
    })
  })

  it('appends the pinned synthetic trial after the original options', async () => {
    serve(Response.json(fixture))
    expect((await managedCapability())?.profiles.map(p => p.id)).toEqual(['manual-v1', portfolio.id, atpSeasonId])
  })
})

function calendar() {
  const starts = [8, 14, 19, 32, 49, 55, 66, 71, 84, 101]
  const edition_portfolio = starts.map((q, i) => {
    const small = i % 5 === 1
    const main_size = small ? 6 : 128
    return {edition_id: ids[i], label: `${runWeek(q)} · Main ${main_size}`, w52_review: {
      main_open:q-5, main_close:q-4, ranking:q-4, qualification_close:q-3, draw:q-1,
      qualification:q, main_start:q+1, main_end:q+(i % 5 === 4 ? 2 : 1),
      qualification_size:small ? 6 : i === 9 ? 192 : 128,
      qualifier_spots:small ? 2 : i === 9 ? 24 : 16, main_size,
    }}
  })
  return {...fixture, edition_portfolio}
}

describe('W52 calendar in the creation review', () => {
  it('binds renamed careers to their own archive order and rejects crossed pins', () => {
    const next = {...binding, profile_id: ordered.id, source_fingerprint: ordered.source_fingerprint}
    expect(readImportedW52(next, calendar, [])).toEqual({status: 'ready', profileId: ordered.id})
    expect(readImportedW52({...next, status: 'unreviewed_generation'}, calendar, [])).toBe('unreviewed_generation')
    for (const [profile, other] of [[fixture, ordered], [ordered, fixture]]) {
      expect(() => readW52Season({...profile, source_fingerprint: other.source_fingerprint})).toThrow()
      expect(() => readImportedW52({...binding, profile_id: profile.id,
        source_fingerprint: other.source_fingerprint}, calendar, ids)).toThrow()
    }
  })
  it('distinguishes prior-season entry, Q and a Main that ends in W52', () => {
    const rows = readW52Season(calendar()).w52Review!
    expect(runWeek(rows[5].main_open)).toBe('S1 W51')
    expect(runWeek(rows[5].ranking)).toBe('S1 W52')
    expect(runWeek(rows[5].qualification_close)).toBe('S2 W01')
    expect(runWeek(rows[9].main_end)).toBe('S2 W52')
    expect(readW52Season(fixture).w52Review).toBeUndefined()
  })

  it.each([{main_end: 104}, {qualification_size:128}, {ranking:101}, {draw:101},
    {main_start:102.5}, {qualifier_spots:16}, {main_open:null}])('rejects inconsistent dates or size %o', patch => {
    const value = calendar()
    Object.assign(value.edition_portfolio[9].w52_review, patch)
    expect(() => readW52Season(value)).toThrow()
  })

  it('does not present a partial schedule as complete', () => {
    const value = calendar()
    Reflect.deleteProperty(value.edition_portfolio[5], 'w52_review')
    expect(() => readW52Season(value)).toThrow()
  })
})

function reviewed() {
  const edition_portfolio = calendar().edition_portfolio.map((member, i) => {
    const large = member.w52_review.main_size === 128
    return {...member, w52_rules: {
      main_seeds: large ? 32 : 2, main_byes: large ? 0 : 2,
      main_wc: large ? 8 : 0, qualification_wc: large ? 8 : 0, decision_slots: 2,
      champion_points: large && i >= 5 ? 111 : 100,
    }}
  })
  return {...fixture, edition_portfolio}
}

describe('frozen W52 sporting rules', () => {
  it('binds renamed careers to their own archive order and rejects crossed pins', () => {
    const next = {...binding, profile_id: ordered.id, source_fingerprint: ordered.source_fingerprint}
    expect(readImportedW52(next, calendar, [])).toEqual({status: 'ready', profileId: ordered.id})
    expect(readImportedW52({...next, status: 'unreviewed_generation'}, calendar, [])).toBe('unreviewed_generation')
    for (const [profile, other] of [[fixture, ordered], [ordered, fixture]]) {
      expect(() => readW52Season({...profile, source_fingerprint: other.source_fingerprint})).toThrow()
      expect(() => readImportedW52({...binding, profile_id: profile.id,
        source_fingerprint: other.source_fingerprint}, calendar, ids)).toThrow()
    }
  })
  it('distinguishes padded fields and the S2 award revision', () => {
    const rows = readW52Season(reviewed()).w52Review!
    expect(rows[1].rules).toMatchObject({main_byes: 2, main_wc: 0})
    expect(rows[5].rules).toMatchObject({qualification_wc: 8, champion_points: 111})
    expect(rows[6].rules?.champion_points).toBe(100)
  })

  it.each([{main_wc: 0}, {main_seeds: 16}, {qualification_wc: 7}, {decision_slots: '2'},
    {main_byes: -1}, {champion_points: 100}])('rejects a changed S2 rule %o', patch => {
    const profile = reviewed()
    Object.assign(profile.edition_portfolio[5].w52_rules, patch)
    expect(() => readW52Season(profile)).toThrow()
  })

  it('rejects partial rules, and ignores injected rules on date-only servers', () => {
    const profile = reviewed()
    Reflect.deleteProperty(profile.edition_portfolio[1], 'w52_rules')
    expect(() => readW52Season(profile)).toThrow()
    const older = calendar()
    Object.assign(older.edition_portfolio[1].w52_review, {rules: {main_wc: 99}})
    expect(readW52Season(older).w52Review![1].rules).toBeUndefined()
  })

  it('only carries pinned date and rule fields into the review', () => {
    const profile = reviewed()
    const member = profile.edition_portfolio[5]
    const dates = {...member.w52_review}
    const rules = {...member.w52_rules}
    Object.assign(member.w52_review, {rules: {main_wc: 99}, entrants: ['future'], private_note: 'ignored'})
    Object.assign(member.w52_rules, {entrants: ['future']})
    expect(readW52Season(profile).w52Review![5]).toEqual({...dates, rules})
  })

  it('requires all ten members and labels even when reading the calendar directly', () => {
    const members = reviewed().edition_portfolio
    const labels = members.map(row => row.label)
    expect(() => readW52Review(members.slice(0, -1), labels.slice(0, -1))).toThrow()
    expect(() => readW52Review(members, [...labels, 'unknown'])).toThrow()
    expect(() => readW52Review(Array(10), labels)).toThrow()
  })

  it('rejects plausible but shifted entry dates on the same fingerprint', () => {
    const profile = calendar()
    profile.edition_portfolio[0].w52_review.main_open--
    expect(() => readW52Season(profile)).toThrow()
  })
})
