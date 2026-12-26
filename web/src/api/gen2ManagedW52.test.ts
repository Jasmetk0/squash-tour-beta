import {afterEach, describe, expect, it, vi} from 'vitest'

import {atpSeasonId, managedCapability, readW52Season} from './gen2Managed'

const ids = [
  'synthetic-large-0-1', 'synthetic-padded-0', 'synthetic-large-0-2', 'synthetic-large-0-3', 'synthetic-large-0-4',
  'synthetic-large-1-1', 'synthetic-padded-1', 'synthetic-large-1-2', 'synthetic-large-1-3', 'synthetic-large-1-4',
]
const fixture = {
  id: atpSeasonId, label: 'Synthetic W52', kind: 'tour', edition_id: 'entry-portfolio',
  source_fingerprint: '6daba78f03543e241799c58c0058cf25df75461c30cabf286620c6213f667b77',
  auto_entry: true, entry_portfolio: true,
  edition_portfolio: ids.map(edition_id => ({edition_id, label: edition_id})),
}

describe('server-owned synthetic W52 package', () => {
  it('only enables automatic Entry for the exact portfolio', () => {
    const profile = readW52Season(fixture)
    expect(profile.auto_entry).toBe(true)
    expect(profile.entry_count).toBe(0)
    expect(profile.entryPortfolio?.map(row => row.edition_id)).toEqual(ids)
  })
  it.each([
    {id: 'foreign'}, {source_fingerprint: '1'.repeat(64)}, {auto_entry: false},
    {edition_portfolio: fixture.edition_portfolio.slice(1)},
    {edition_portfolio: [...fixture.edition_portfolio].reverse()},
    {edition_portfolio: Array(10).fill(fixture.edition_portfolio[0])},
  ])('rejects a changed profile', patch => {
    expect(() => readW52Season({...fixture, ...patch})).toThrow()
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

  it('appends the pinned synthetic trial after the original options', async () => {
    serve(Response.json(fixture))
    expect((await managedCapability())?.profiles.map(p => p.id)).toEqual(['manual-v1', portfolio.id, atpSeasonId])
  })
})
