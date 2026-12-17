import {cleanup, render, screen} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {MemoryRouter, Route, Routes} from 'react-router-dom'
import {afterEach, beforeEach, expect, it, vi} from 'vitest'

import {ManagedViewerEntryPage} from './ManagedViewerEntries'

const base = '/viewer/gen2/runs/run-native'
const scope = {run_id:'run-native', viewer_branch_id:'branch-native'}

function json(value:unknown, status=200) {
  return new Response(JSON.stringify(value), {status, headers:{'Content-Type':'application/json'}})
}

function page(query:string) {
  return render(<MemoryRouter initialEntries={[base + query]}>
    <Routes>
      <Route path="/viewer/gen2/runs/:nativeViewerRunId" element={<ManagedViewerEntryPage/>}/>
    </Routes>
  </MemoryRouter>)
}

beforeEach(() => localStorage.setItem('squash-engine-language-v1', 'en'))
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

it('opens real publication links and pins pagination before requesting any older history', async () => {
  const net = vi.fn((url:string, init?:RequestInit) => {
    expect(init?.method).toBeUndefined()
    const {pathname,searchParams} = new URL(url,'http://127.0.0.1')
    if (pathname.endsWith('/ranking-history')) {
      const cursor = searchParams.get('before_revision_id')
      expect(searchParams.get('revision_id')).toBe('current-rev')
      return json({...scope,schema_version:'gen2_managed_viewer_ranking_history.v1',
        revision_id:'current-rev',next_before_revision_id:cursor ? null : 'week9-rev',history_limited:false,
        rows:cursor ? [{revision_id:'week8-rev',season_index:0,week:8}]
          : [{revision_id:'current-rev',season_index:0,week:10},{revision_id:'week9-rev',season_index:0,week:9}]})
    }
    const rev = searchParams.get('revision_id') ?? 'current-rev'
    return json({...scope,schema_version:'gen2_managed_viewer_ranking.v1',revision_id:rev,
      ranking_week:{season_index:0,week:rev === 'current-rev' ? 10 : 8},offset:0,next_offset:null,total_rows:1,
      rows:[{rank:1,player_id:'p1',display_name:'Player one',points:rev === 'current-rev' ? 240 : 12}]})
  })
  vi.stubGlobal('fetch',net)
  page('?view=ranking')
  await screen.findByText('240')
  await userEvent.click(screen.getByRole('link',{name:'Ranking history'}))
  expect(await screen.findByRole('link',{name:'S1 W10'})).toHaveAttribute('href',base+'?view=ranking&revision_id=current-rev')
  expect(screen.queryByText('240')).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('link',{name:'Older publications'}))
  expect(net).toHaveBeenLastCalledWith(base+'/ranking-history?before_revision_id=week9-rev&revision_id=current-rev',
    expect.objectContaining({cache:'no-store'}))
  await userEvent.click(await screen.findByRole('link',{name:'S1 W8'}))
  expect(await screen.findByText('12')).toBeInTheDocument()
  expect(net).toHaveBeenLastCalledWith(base+'/ranking?revision_id=week8-rev',expect.anything())
})

it('rejects a continuation without a pinned Saved revision', async () => {
  const net = vi.fn()
  vi.stubGlobal('fetch',net)
  page('?view=ranking-history&before_revision_id=week9-rev')
  expect(screen.getByRole('alert')).toHaveTextContent('Invalid public Entry view.')
  expect(net).not.toHaveBeenCalled()
})

it('shows incomplete exact history rather than inventing older publications', async () => {
  vi.stubGlobal('fetch',vi.fn(() => json({...scope,schema_version:'gen2_managed_viewer_ranking_history.v1',
    revision_id:'current-rev',next_before_revision_id:null,history_limited:true,rows:[]})))
  page('?view=ranking-history&revision_id=current-rev')
  expect(await screen.findByText('The history read limit was reached.')).toBeInTheDocument()
  expect(screen.queryByRole('link',{name:'Older publications'})).not.toBeInTheDocument()
})

it('opens an Entry publication within the selected Edition and keeps the slot distinct', async () => {
  const net = vi.fn((url:string) => {
    const {pathname,searchParams} = new URL(url,'http://127.0.0.1')
    expect(searchParams.get('edition_id')).toBe('synthetic-a')
    if (pathname.endsWith('/entry-history')) {
      return json({...scope,schema_version:'gen2_managed_viewer_entry_history.v1',
        edition_id:'synthetic-a',revision_id:'current-rev',next_before_revision_id:null,history_limited:false,rows:[
          {revision_id:'second-entry',season_index:0,week:5,slot:2},
          {revision_id:'first-entry',season_index:0,week:5,slot:1},
        ]})
    }
    return json({...scope,schema_version:'gen2_managed_viewer_entries.v1',revision_id:'first-entry',
      edition_id:'synthetic-a',publication:{season_index:0,week:5,slot:1,draw_outcome:null},
      offset:0,next_offset:null,total_rows:1,
      rows:[{player_id:'p1',display_name:'Historic player',origin:'main',status:'provisional'}]})
  })
  vi.stubGlobal('fetch',net)
  page('?view=entry-history&edition_id=synthetic-a&revision_id=current-rev')
  expect(await screen.findByRole('link',{name:'S1 W5 · slot 2'})).toHaveAttribute('href',base+'?revision_id=second-entry&edition_id=synthetic-a')
  await userEvent.click(screen.getByRole('link',{name:'S1 W5 · slot 1'}))
  expect(await screen.findByText(/Historic player · Main · Provisional/)).toBeInTheDocument()
  expect(net).toHaveBeenLastCalledWith(base+'/entries?revision_id=first-entry&edition_id=synthetic-a',expect.anything())
})
