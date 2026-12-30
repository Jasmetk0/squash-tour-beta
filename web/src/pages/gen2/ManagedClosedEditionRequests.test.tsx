import {act, cleanup, renderHook, waitFor} from '@testing-library/react'
import {afterEach, expect, it, vi} from 'vitest'

import {readClosedEdition} from '../../api/gen2ClosedSeasons'
import type {ManagedTour} from '../../api/gen2ManagedTour'
import {useSelectedClosedEdition} from './useSelectedClosedEdition'

const owner = {run_id:'r',branch_id:'b',saved_head_revision_id:'head',draft_version:0,
  checkpoint_fingerprint:'c'.repeat(64),tour_fingerprint:'d'.repeat(64)}
function tour(changes:Partial<typeof owner> = {}):ManagedTour {
  return {snapshot:'same-position',view:{...owner,...changes,edition_evidence:{},state:{week:{season_index:0}},
    deferred_history:{schema_version:'gen2_deferred_history.v2',complete:false,seasons:[{season_index:0,
      editions:['a','b'].map(id => ({edition_id:id,name:id,week:{season_index:0,week:2}}))}]}}} as unknown as ManagedTour
}
function delayed() {
  const calls:{signal:AbortSignal; reply:(id:string,status?:number,view?:Partial<typeof owner>)=>void}[] = []
  vi.stubGlobal('fetch',vi.fn((_url:string, init:RequestInit) => new Promise<Response>(resolve => {
    calls.push({signal:init.signal!,reply:(id,status=200,view={}) => resolve(Response.json({
      ...owner,...view,schema_version:'gen2_closed_history.v1',edition_evidence:{[id]:{matches:[],results:[]}},
    },{status,headers:{'X-Gen2-Managed-Snapshot':'same-position'}}))})
  })))
  return calls
}
afterEach(() => {cleanup(); vi.unstubAllGlobals()})

it('shares only pending reads, and lets the manual view finish after selection moves away', async () => {
  const calls = delayed(), current = tour()
  const automatic = renderHook(() => useSelectedClosedEdition(current,'a'))
  const manual = readClosedEdition(current,'a',new AbortController().signal)
  expect(calls).toHaveLength(1)
  automatic.unmount()
  expect(calls[0].signal.aborted).toBe(false)
  calls[0].reply('a')
  await expect(manual).resolves.toEqual({matches:[],results:[]})
  const again = readClosedEdition(current,'a')
  expect(calls).toHaveLength(2)
  calls[1].reply('a',409)
  await expect(again).rejects.toThrow()
  const retry = readClosedEdition(current,'a')
  expect(calls).toHaveLength(3)
  calls[2].reply('a')
  await expect(retry).resolves.toEqual({matches:[],results:[]})
})

it('detaches one caller, cancels the last and ignores a late completion during retry', async () => {
  const calls = delayed(), current = tour()
  const a = new AbortController(), b = new AbortController()
  const first = readClosedEdition(current,'a',a.signal)
  const next = readClosedEdition(current,'a',b.signal)
  expect(calls).toHaveLength(1)
  a.abort()
  await expect(first).rejects.toMatchObject({name:'AbortError'})
  expect(calls[0].signal.aborted).toBe(false)
  b.abort()
  await expect(next).rejects.toMatchObject({name:'AbortError'})
  expect(calls[0].signal.aborted).toBe(true)
  const retry = readClosedEdition(current,'a')
  await act(async () => calls[0].reply('a'))
  const joined = readClosedEdition(current,'a')
  expect(calls).toHaveLength(2)
  calls[1].reply('a')
  expect(await retry).toEqual(await joined)
})

it('hides the first A on A → B → A even when the new A fails and B answers last', async () => {
  const calls = delayed(), current = tour()
  const hook = renderHook(id => useSelectedClosedEdition(current,id),{initialProps:'a'})
  calls[0].reply('a')
  await waitFor(() => expect(hook.result.current).toBeDefined())
  hook.rerender('b')
  hook.rerender('a')
  expect(calls[1].signal.aborted).toBe(true)
  expect(hook.result.current).toBeUndefined()
  await act(async () => {calls[2].reply('a',409); calls[1].reply('b')})
  expect(hook.result.current).toBeUndefined()
})

it.each([{run_id:'another'}, {branch_id:'fork'}, {saved_head_revision_id:'saved'}, {draft_version:2},
  {tour_fingerprint:'e'.repeat(64)}, {checkpoint_fingerprint:'f'.repeat(64)}])(
  'keeps in-flight requests independent across a changed position %j', async change => {
    const calls = delayed()
    const old = readClosedEdition(tour(),'a')
    const fresh = readClosedEdition(tour(change),'a')
    expect(calls).toHaveLength(2)
    calls[1].reply('a')
    await expect(fresh).rejects.toThrow('career changed')
    calls[0].reply('a')
    await expect(old).resolves.toBeDefined()
  })
