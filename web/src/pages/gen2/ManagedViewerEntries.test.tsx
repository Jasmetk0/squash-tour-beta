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

it('renders only the selected Saved score and pins pagination', async () => {
  const net = vi.fn((url:string) => {
    const {pathname,searchParams} = new URL(url,'http://127.0.0.1')
    expect(searchParams.get('edition_id')).toBe('synthetic-a')
    const rev = searchParams.get('revision_id') ?? 'current-rev'
    if (pathname.endsWith('/entries')) {
      return json({...scope,schema_version:'gen2_managed_viewer_entries.v1',revision_id:rev,
        edition_id:'synthetic-a',publication:{season_index:0,week:5,slot:2,draw_outcome:'drawn'},
        offset:0,next_offset:null,total_rows:1,
        rows:[{player_id:'p1',display_name:'Historic One',origin:'main',status:'confirmed'}]})
    }
    const completed = !searchParams.get('offset')
    return json({...scope,schema_version:'gen2_managed_viewer_edition_scores.v1',revision_id:rev,edition_id:'synthetic-a',
      confirmed:true,offset:completed ? 0 : 1,next_offset:completed ? 1 : null,total_rows:2,
      rows:[{season_index:0,week:9,slot:completed ? 7 : 12,player_a_id:'p1',player_b_id:'p2',
        winner_player_id:completed ? 'p1' : 'p2',player_a_name:'Historic One',player_b_name:'Historic Two',
        games_a:completed ? 3 : 1,games_b:completed ? 2 : 3,retired:false,
        hidden_health:'must never appear',match_id:'internal proof only'}]})
  })
  vi.stubGlobal('fetch',net)
  page('?edition_id=synthetic-a&revision_id=current-rev')
  await userEvent.click(await screen.findByRole('link',{name:'Edition scores'}))
  expect(await screen.findByRole('cell',{name:'3 – 2'})).toBeInTheDocument()
  expect(screen.getByRole('cell',{name:'Historic One'})).toBeInTheDocument()
  expect(screen.queryByText('must never appear')).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('link',{name:'Next page'}))
  expect(await screen.findByRole('cell',{name:'1 – 3'})).toBeInTheDocument()
  expect(screen.queryByRole('cell',{name:'3 – 2'})).not.toBeInTheDocument()
  expect(net).toHaveBeenLastCalledWith(base+'/edition-scores?revision_id=current-rev&edition_id=synthetic-a&offset=1',
    expect.objectContaining({cache:'no-store'}))
})

it('does not present a draw or an unconfirmed revision as a completed score', async () => {
  vi.stubGlobal('fetch',vi.fn(() => json({...scope,schema_version:'gen2_managed_viewer_edition_scores.v1',
    edition_id:'synthetic-a',revision_id:'before-confirmation',confirmed:false,offset:0,
    next_offset:null,total_rows:0,rows:[]})))
  page('?view=edition-scores&edition_id=synthetic-a&revision_id=before-confirmation')
  expect(await screen.findByText('No confirmed results in this revision.')).toBeInTheDocument()
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
})

it('continues across empty dense-week pages without putting a ticket in the fetch URL', async () => {
  const first = 'a'.repeat(32), second = 'b'.repeat(32)
  const net = vi.fn((url:string, init?:RequestInit) => {
    const target = new URL(url,'http://127.0.0.1')
    expect(target.search).not.toContain(first)
    expect(target.search).not.toContain(second)
    expect(target.hash).toBe('')
    const scan = new Headers(init?.headers).get('X-Gen2-Viewer-Scan')
    const done = scan === second
    if (scan !== null) expect(target.searchParams.get('revision_id')).toBe('current-rev')
    return json({...scope,schema_version:'gen2_managed_viewer_ranking_history.v1',revision_id:'current-rev',
      next_before_revision_id:null,history_limited:!done,scan_continuation:done ? null : scan === first ? second : first,
      rows:done ? [{revision_id:'actual-public-week',season_index:0,week:8}] : []})
  })
  vi.stubGlobal('fetch',net)
  page('?view=ranking-history')
  const link = await screen.findByRole('link',{name:'Continue checking earlier publications'})
  expect(link).toHaveAttribute('href',base+'?view=ranking-history&revision_id=current-rev#scan='+first)
  expect(screen.queryByRole('link',{name:'S1 W8'})).not.toBeInTheDocument()
  await userEvent.click(link)
  const again = await screen.findByRole('link',{name:'Continue checking earlier publications'})
  expect(again).toHaveAttribute('href',base+'?view=ranking-history&revision_id=current-rev#scan='+second)
  await userEvent.click(again)
  expect(await screen.findByRole('link',{name:'S1 W8'})).toHaveAttribute('href',base+'?view=ranking&revision_id=actual-public-week')
  expect(screen.queryByRole('link',{name:'Continue checking earlier publications'})).not.toBeInTheDocument()
  expect(net).toHaveBeenCalledTimes(3)
})

it('expires without showing stale ranking links and restarts the pinned anchor without a ticket', async () => {
  const token = 'z'.repeat(32)
  const net = vi.fn((_:string, init?:RequestInit) => {
    if (new Headers(init?.headers).get('X-Gen2-Viewer-Scan')) return json({},410)
    return json({...scope,schema_version:'gen2_managed_viewer_ranking_history.v1',revision_id:'current-rev',
      next_before_revision_id:null,history_limited:false,scan_continuation:null,
      rows:[{revision_id:'published-rev',season_index:0,week:9}]})
  })
  vi.stubGlobal('fetch',net)
  page('?view=ranking-history&revision_id=current-rev#scan='+token)
  expect(await screen.findByRole('alert')).toHaveTextContent('This history continuation is no longer available.')
  await userEvent.click(screen.getByRole('link',{name:'Restart from this Saved revision'}))
  expect(await screen.findByRole('link',{name:'S1 W9'})).toBeInTheDocument()
  expect(net).toHaveBeenLastCalledWith(base+'/ranking-history?revision_id=current-rev',
    expect.objectContaining({headers:{Accept:'application/json'}}))
})

it('does not follow a repeated continuation returned by the server', async () => {
  const token = 'b'.repeat(32)
  vi.stubGlobal('fetch',vi.fn(() => json({...scope,schema_version:'gen2_managed_viewer_ranking_history.v1',
    revision_id:'current-rev',next_before_revision_id:null,history_limited:true,scan_continuation:token,rows:[]})))
  page('?view=ranking-history&revision_id=current-rev#scan='+token)
  expect(await screen.findByRole('alert')).toHaveTextContent('This history continuation is no longer available.')
  expect(screen.queryByRole('link',{name:'Continue checking earlier publications'})).not.toBeInTheDocument()
})

it('pins native player pages and selects an exact player outside the first page without revealing ratings', async () => {
  const net = vi.fn((url:string, init?:RequestInit) => {
    expect(init?.method).toBeUndefined()
    const {pathname,searchParams} = new URL(url,'http://127.0.0.1')
    expect(pathname).toBe(base+'/players')
    const offset = Number(searchParams.get('offset') ?? '0')
    const player = searchParams.get('player_id')
    if (offset || player) expect(searchParams.get('revision_id')).toBe('current-rev')
    const last = offset > 0 || player !== null
    return json({...scope,schema_version:'gen2_managed_viewer_players.v1',revision_id:'current-rev',
      week:{season_index:0,week:5},player_id:player,offset,next_offset:last ? null : 1,total_rows:player ? 1 : 2,
      rows:[{player_id:last ? 'p2' : 'p1',display_name:last ? 'Player two' : 'Player one',
        country_code:'CZE',age:23,status:'active',tour_entry_season_index:0,tour_entry_week:1,
        current_ovr:178,hidden_trait:'private evidence'}]})
  })
  vi.stubGlobal('fetch',net)
  page('?view=players')
  expect(await screen.findByRole('link',{name:'Player one'})).toBeInTheDocument()
  await userEvent.click(screen.getByRole('link',{name:'Next page'}))
  expect(await screen.findByRole('link',{name:'Player two'})).toHaveAttribute('href',
    base+'?view=players&revision_id=current-rev&player_id=p2')
  await userEvent.click(screen.getByRole('link',{name:'Player two'}))
  expect(await screen.findByRole('cell',{name:'Player two'})).toBeInTheDocument()
  expect(net).toHaveBeenLastCalledWith(base+'/players?revision_id=current-rev&player_id=p2',
    expect.objectContaining({cache:'no-store'}))
  expect(screen.queryByText('178')).not.toBeInTheDocument()
  expect(screen.queryByText('private evidence')).not.toBeInTheDocument()
  expect(screen.queryByRole('cell',{name:'Player one'})).not.toBeInTheDocument()
})

it('rejects an exact player without its revision and an unbound later roster page', () => {
  const net = vi.fn()
  vi.stubGlobal('fetch',net)
  const first = page('?view=players&player_id=p2')
  expect(screen.getByRole('alert')).toBeInTheDocument()
  first.unmount()
  page('?view=players&offset=30')
  expect(screen.getByRole('alert')).toBeInTheDocument()
  expect(net).not.toHaveBeenCalled()
})

it('rejects a mismatched exact native player response', async () => {
  vi.stubGlobal('fetch',vi.fn(() => json({...scope,schema_version:'gen2_managed_viewer_players.v1',
    revision_id:'current-rev',week:{season_index:0,week:5},player_id:'p2',offset:0,next_offset:null,total_rows:1,
    rows:[{player_id:'p1',display_name:'Wrong player',country_code:'CZE',age:23,status:'active',
      tour_entry_season_index:0,tour_entry_week:1}]})))
  page('?view=players&revision_id=current-rev&player_id=p2')
  expect(await screen.findByRole('alert')).toHaveTextContent('The Saved players are unavailable.')
  expect(screen.queryByText('Wrong player')).not.toBeInTheDocument()
})
