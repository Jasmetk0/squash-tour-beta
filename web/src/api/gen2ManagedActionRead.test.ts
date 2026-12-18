import {afterEach, describe, expect, it, vi} from 'vitest'
import {inspectManagedAction} from './gen2ManagedActionRead'

afterEach(() => vi.unstubAllGlobals())

const scope = {run: 'signed-run', branch: 'signed-branch'}

describe('explicit compact Managed GET', () => {
  it('rejects an ambiguous selected position before calling fetch', async () => {
    const fetch = vi.fn()
    vi.stubGlobal('fetch', fetch)
    await expect(inspectManagedAction({...scope, branch: '..'})).rejects.toThrow('Invalid selected')
    await expect(inspectManagedAction({...scope, snapshot: 'not-a-snapshot'})).rejects.toThrow('Invalid selected')
    expect(fetch).not.toHaveBeenCalled()
  })

  it('does not fall back or post when the opted-in response omits authority', async () => {
    const fetch = vi.fn().mockResolvedValue(new Response('{}', {headers: {'Content-Type': 'application/json'}}))
    vi.stubGlobal('fetch', fetch)
    const signal = new AbortController().signal
    await expect(inspectManagedAction(scope, signal)).rejects.toThrow('Invalid Managed Tour action inspection')
    expect(fetch).toHaveBeenCalledTimes(1)
    expect(fetch).toHaveBeenCalledWith('/admin/gen2/runs/signed-run/branches/signed-branch/calendar-tour/action-inspection',
      {method: 'GET', headers: {Accept: 'application/json'}, body: undefined,
        cache: 'no-store', credentials: 'same-origin', redirect: 'error', signal})
  })
})
