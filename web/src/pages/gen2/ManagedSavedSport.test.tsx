import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'

import type {TourView} from '../../api/calendarTour'
import {inspectRankingContributions, inspectSavedMatchDetails, inspectSavedSport, type SavedSportRevision} from '../../api/gen2SavedSport'
import {LanguageProvider} from '../../i18n/LanguageContext'
import {ManagedSavedSport} from './ManagedSavedSport'

const view = {run_id:'run',branch_id:'branch'} as TourView
const row: SavedSportRevision = {
  revision_id:'saved', root:'a'.repeat(64), revision_branch_id:'branch', sequence:2, kind:'save',
  parent_revision_id:'initial', parent_root:'b'.repeat(64), sporting_branch_id:'branch', is_shared_revision:false, is_branch_head:false, season_index:1, week:2,
}
const envelope = {run_id:view.run_id,branch_id:view.branch_id,revision_id:row.revision_id,root:row.root}
const matches = Array.from({length:9},(_,i) => ({
  match_id:'tour:match:' + (i+1), player_a_id:'a', player_a_name:'First ' + (i+1),
  player_b_id:'b', player_b_name:'Second ' + (i+1), winner_player_id:'a', winner_player_name:'First ' + (i+1), rally_count:51,
}))
afterEach(() => {
  cleanup()
  localStorage.clear()
  vi.unstubAllGlobals()
})

function mockSeason(wrongRoot=false, changedPage='') {
  const network = vi.fn((path:string, init?:RequestInit) => {
    expect(init?.method ?? 'GET').toBe('GET')
    const url = new URL(path,'http://127.0.0.1')
    expect(url.pathname.startsWith('/admin/gen2/runs/run/branches/branch/calendar-tour/saved-revisions/saved/')).toBe(true)
    const params = url.searchParams
    let response: unknown
    if (url.pathname.endsWith('/sport-history')) {
      const kind = params.get('kind')
      const data = kind === 'editions'
        ? [{edition_id:'test-edition',name:'Test edition',season_index:0,week:4,confirmed:true}]
        : matches
      response = {
        ...envelope, schema_version:'gen2_managed_saved_sport_history.v1', kind, edition_id:params.get('edition_id'),
        player_id:null, offset:0, next_offset:null, total_rows:data.length, rows:data,
      }
    } else {
      expect(url.pathname.endsWith('/match-details')).toBe(true)
      const offset = Number(params.get('rally_offset') ?? 0)
      response = {
        ...envelope, root:wrongRoot ? 'f'.repeat(64) : envelope.root, schema_version:'gen2_managed_saved_match_details.v1',
        matches:params.getAll('match_id').map(mid => ({
          ...matches.find(m => m.match_id === mid), season_index:changedPage === 'future' ? 2 : 0,
          week:offset && changedPage === 'week' ? 5 : 4,
          sets_a:3, sets_b:offset && changedPage === 'sets' ? 1 : 0,
          termination_reason:offset && changedPage === 'termination' ? 'RET' : 'COMPLETED',
          games:[{number:1,points_a:11,points_b:offset && changedPage === 'points' ? 8 : 7,
            ended_by_retirement:!!offset && changedPage === 'retirement'}], rally_offset:offset, next_rally_offset:offset ? null : 50, rallies:Array.from({length:Math.min(50, 51-offset)}, (_,i) => ({
            index:offset+i+1, set:1, winner_player_id:'a', points_a:1, points_b:0, call:'POINT_AWARDED',
            event_hash:i.toString(16).padStart(64,'0'),
          })),
        })),
      }
    }
    return new Response(JSON.stringify(response),{headers:{'Content-Type':'application/json'}})
  })
  vi.stubGlobal('fetch',network)
  localStorage.setItem('squash-engine-language-v1','en')
  render(<LanguageProvider><ManagedSavedSport view={view} row={row} locked={false}/></LanguageProvider>)
  return network
}

it('allows an empty list only at zero and rejects a cursor at or beyond the end', async () => {
  const signal = new AbortController().signal
  vi.stubGlobal('fetch', vi.fn((path:string) => {
    const offset = Number(new URL(path,'http://localhost').searchParams.get('offset'))
    return Response.json({...envelope, schema_version:'gen2_managed_saved_sport_history.v1',
      kind:'players', player_id:null, edition_id:null, offset, total_rows:offset ? 30 : 0, next_offset:null,
      rows:offset === 29 ? [{player_id:'last',display_name:null}] : []})
  }))
  const page = (offset:number) => inspectSavedSport(view,row,'players',offset,signal)
  expect((await page(0)).rows).toEqual([])
  expect((await page(29)).rows).toHaveLength(1)
  for (const offset of [30,31]) await expect(page(offset)).rejects.toThrow('Saved page')
})

it('rejects a matching but empty terminal rally page', async () => {
  mockSeason()
  const details = (offset:number) => inspectSavedMatchDetails(view,row,[matches[0].match_id],new AbortController().signal,offset)
  expect((await details(50))[0].rallies).toHaveLength(1)
  for (const offset of [51,52]) await expect(details(offset)).rejects.toThrow('Invalid Saved match detail')
})

it.each(['valid','duplicate','sum','total','zeros','return','impossible week'])('checks counted tournaments across pages (%s)', async scenario => {
  const signal = new AbortController().signal
  const player = {playerId:'first',rank:1,points:31,fingerprint:'c'.repeat(64),season:1,week:2}
  const entries = Array.from({length:31},(_,i) => ({edition_id:'cup-'+i, qualification_points:0, main_points:1,
    completed_week:{season_index:0,week:4}}))
  const fetchPage = vi.fn((path:string) => {
    const offset = Number(new URL(path,'http://localhost').searchParams.get('offset'))
    return Response.json({...envelope,schema_version:'gen2_managed_saved_ranking_contributions.v1',
      ranking_fingerprint:player.fingerprint, ranking_week:{season_index:1,week:2}, player_id:'first',points:31,rank:1,
      disciplinary_zero_count:offset && scenario === 'zeros' ? 1 : 0,
      offset,total_rows:entries.length,next_offset:offset ? null : 30,rows:entries.slice(offset,offset+30)})
  })
  vi.stubGlobal('fetch',fetchPage)
  const first = await inspectRankingContributions(historyView,row,0,signal,player)
  if (scenario === 'duplicate') entries[30].edition_id = entries[0].edition_id
  if (scenario === 'impossible week') entries[30].completed_week.week = 999
  if (scenario === 'sum') entries[30].main_points = 0
  if (scenario === 'total') entries.push({...entries[30],edition_id:'another',main_points:0})
  const next = inspectRankingContributions(historyView,row,30,signal,player,first)
  if (scenario === 'valid' || scenario === 'return') {
    const last = await next
    if (scenario === 'return') entries.reverse()
    const previous = inspectRankingContributions(historyView,row,0,signal,player,last)
    if (scenario === 'return') await expect(previous).rejects.toThrow('breakdown')
    else expect((await previous).rows).toEqual(first.rows)
    expect(fetchPage).toHaveBeenCalledTimes(3)
  } else await expect(next).rejects.toThrow('breakdown')
})

it('loads selected Saved matches in one bounded GET and pages one match without dropping its siblings', async () => {
  const network = mockSeason()
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Saved tournaments'}))
  await user.click(await screen.findByRole('button',{name:'Confirmed matches'}))
  const boxes = await screen.findAllByRole('checkbox')
  for (const box of boxes.slice(0,8)) await user.click(box)
  expect(boxes[8]).toBeDisabled()
  await user.click(screen.getByRole('button',{name:'Load selected match details (8/8)'}))
  const tables = await screen.findAllByRole('table')
  expect(tables).toHaveLength(8)
  const [firstTable,...siblings] = tables
  const otherRows = siblings.map(table => table.querySelector('tbody tr'))
  expect(screen.getAllByText('Game 1: 11 : 7')).toHaveLength(8)
  const detail = network.mock.calls.filter(([url]) => url.includes('/match-details'))
  expect(detail).toHaveLength(1)
  expect(new URL(detail[0][0],'http://127.0.0.1').searchParams.getAll('match_id')).toEqual(matches.slice(0,8).map(m => m.match_id))
  await user.click(screen.getAllByRole('button',{name:'Next rallies'})[0])
  await waitFor(() => {
    const rows = within(firstTable).getAllByRole('row')
    expect(rows).toHaveLength(2) // header and the final rally
    expect(within(rows[1]).getByRole('cell',{name:'51'})).toBeInTheDocument()
  })
  for (const row of otherRows) expect(row).toBeInTheDocument()
  expect(screen.getAllByRole('table')).toHaveLength(8)
  await user.click(screen.getByRole('button',{name:'Previous rallies'}))
  await waitFor(() => {
    const rows = within(firstTable).getAllByRole('row')
    expect(rows).toHaveLength(51)
    expect(within(rows[50]).getByRole('cell',{name:'50'})).toBeInTheDocument()
  })
  for (const row of otherRows) expect(row).toBeInTheDocument()
  await user.click(screen.getByRole('button',{name:'Saved tournaments'}))
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
})

it.each(['week','sets','points','termination','retirement'])('rejects a changed %s on the next Saved rally page', async change => {
  mockSeason(false, change)
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Saved tournaments'}))
  await user.click(await screen.findByRole('button',{name:'Confirmed matches'}))
  await user.click((await screen.findAllByRole('checkbox'))[0])
  await user.click(screen.getByRole('button',{name:'Load selected match details (1/8)'}))
  expect(await screen.findByText('Game 1: 11 : 7')).toBeInTheDocument()
  await user.click(screen.getByRole('button',{name:'Next rallies'}))
  expect(await screen.findByRole('alert')).toHaveTextContent('Saved match score or week changed between requests')
  expect(screen.queryByRole('article')).not.toBeInTheDocument()
})

it.each(['root','future'])('rejects mismatched Saved match evidence before rendering rallies (%s)', async failure => {
  mockSeason(failure === 'root', failure)
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Saved tournaments'}))
  await user.click(await screen.findByRole('button',{name:'Confirmed matches'}))
  await user.click((await screen.findAllByRole('checkbox'))[0])
  await user.click(screen.getByRole('button',{name:'Load selected match details (1/8)'}))
  expect(await screen.findByRole('alert')).toHaveTextContent('Invalid Saved match detail')
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
})

it.each(['valid','stale','same week','next week','shifted publication'])('binds points breakdown to selected publication (%s)', async scenario => {
  const fingerprint = 'c'.repeat(64)
  const week = {season_index:0,week:5}
  const common = {...envelope,offset:0,next_offset:null,total_rows:1,
    ranking_week:week, ranking_fingerprint:fingerprint}
  const network = vi.fn((path:string, init?:RequestInit) => {
    expect(init?.method ?? 'GET').toBe('GET')
    const url = new URL(path,'http://127.0.0.1')
    const params = url.searchParams
    let response: unknown
    if (url.pathname.endsWith('/sport-history')) {
      response = {...common,schema_version:'gen2_managed_saved_sport_history.v1',kind:'publications',edition_id:null,player_id:null,
        rows:[{...week,ordinal:4,fingerprint}]}
    } else {
      expect(url.pathname.endsWith('/saved-revisions/saved/ranking')).toBe(true)
      expect(params.get('ordinal')).toBe('4')
      if (params.get('player_id')) {
        expect(params.get('player_id')).toBe('player-1')
        response = {...common,schema_version:'gen2_managed_saved_ranking_contributions.v1',
          ranking_fingerprint:scenario === 'stale' ? 'f'.repeat(64) : fingerprint,
          player_id:'player-1',points:20,rank:1,disciplinary_zero_count:0,
          rows:[{edition_id:'test-edition',completed_week:{season_index:0,
            week:scenario === 'same week' ? 5 : scenario === 'next week' ? 6 : 4}, qualification_points:5,main_points:15}]}
      } else {
        response = {...common,schema_version:'gen2_managed_saved_ranking.v1',
          ranking_week:scenario === 'shifted publication' ? {...week,week:4} : week,
          rows:[{player_id:'player-1',display_name:'First player',points:20,rank:1}]}
      }
    }
    return new Response(JSON.stringify(response),{headers:{'Content-Type':'application/json'}})
  })
  vi.stubGlobal('fetch',network)
  localStorage.setItem('squash-engine-language-v1','en')
  render(<LanguageProvider><ManagedSavedSport view={view} row={row} locked={false}/></LanguageProvider>)
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Saved ranking publications'}))
  await user.click(await screen.findByRole('button',{name:'S1 · W5'}))
  if (scenario === 'shifted publication') {
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid Saved ranking page')
    expect(screen.queryByText('First player')).not.toBeInTheDocument()
    expect(network).toHaveBeenCalledTimes(2)
    return
  }
  await user.click(await screen.findByRole('button',{name:'Points breakdown: First player'}))
  if (scenario !== 'valid') {
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid Saved ranking points breakdown')
    expect(screen.queryByRole('region',{name:'Counted points breakdown'})).not.toBeInTheDocument()
  } else {
    const section = await screen.findByRole('region',{name:'Counted points breakdown'})
    expect(section).toHaveTextContent('test-edition · S1 · W4 · Qualifying: 5 · Main draw: 15')
    expect(section).toHaveTextContent('First player · #1 · 20 points')
  }
})

it.each([false,true])('renders only the public fields in a Saved Entry list (private sentinel: %s)', async leak => {
  const publication = {season_index:0,week:3,slot:1,draw_outcome:null}
  const network = vi.fn((path:string, init?:RequestInit) => {
    expect(init?.method).toBe('GET')
    const url = new URL(path,'http://127.0.0.1')
    expect(url.pathname).toContain('/saved-revisions/saved/')
    const kind = url.searchParams.get('kind')
    const editionId = url.searchParams.get('edition_id')
    const rows = kind === 'entry-editions' ? [{...publication,edition_id:'test-edition',name:'Test Edition'}]
      : [{player_id:'actual',display_name:'Public Name',origin:'main',status:'provisional',
        ...(leak ? {hidden_priority:'PRIVATE_SENTINEL'} : {})}]
    const result = {...envelope,schema_version:'gen2_managed_saved_sport_history.v1',kind,edition_id:editionId,
      player_id:null,offset:0,next_offset:null,total_rows:1,rows,
      ...(kind === 'entry-applications' ? {entry_publication:publication} : {})}
    return new Response(JSON.stringify(result),{headers:{'Content-Type':'application/json'}})
  })
  vi.stubGlobal('fetch',network)
  localStorage.setItem('squash-engine-language-v1','en')
  render(<LanguageProvider><ManagedSavedSport view={view} row={row} locked={false}/></LanguageProvider>)
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Published Entry lists'}))
  await user.click(await screen.findByRole('button',{name:'Published applicants: Test Edition'}))
  if (leak) {
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid Saved sport history')
    expect(screen.queryByText(/Public Name/)).not.toBeInTheDocument()
  } else {
    expect(await screen.findByText(/Public Name.*Provisional application/)).toHaveTextContent('Applied in Main Entry window')
    expect(screen.getByText('Published after slot 1 · S1 · W3')).toBeInTheDocument()
  }
  expect(screen.queryByText('PRIVATE_SENTINEL')).not.toBeInTheDocument()
})

it.each(['valid','foreign player','wrong week','wrong query'])('pins search, publication and played matches (%s)', async scenario => {
  const pid = 'first-id'
  const edition = 'cup-2026'
  const fingerprint = 'c'.repeat(64)
  const week = {season_index:1,week:2}
  const network = vi.fn((path:string, init?:RequestInit) => {
    expect(init?.method).toBe('GET')
    const url = new URL(path,'http://127.0.0.1')
    const params = url.searchParams
    const kind = params.get('kind')
    const response = (rows:unknown[], extra:Record<string,unknown> = {}) => new Response(JSON.stringify({
      ...envelope, schema_version:'gen2_managed_saved_sport_history.v1', offset:0,
      next_offset:null, total_rows:rows.length, kind, edition_id:params.get('edition_id'),
      player_id:params.get('player_id'), rows, ...extra,
    }),{headers:{'Content-Type':'application/json'}})
    if (kind === 'players') {
      const q = params.get('q')
      if (!q) return response(Array.from({length:30},(_,i) => ({player_id:'other-'+i,display_name:null})),
        {total_rows:31,next_offset:30})
      expect(q).toBe('Cerny')
      return response([{player_id:pid,display_name:'Černý'}],{q:scenario === 'wrong query' ? 'Other' : q})
    }
    expect(params.get('player_id')).toBe(pid)
    if (kind === 'player-publications') {
      expect(params.get('limit')).toBe('8')
      return response([{...week,ordinal:53,fingerprint,rank:2,points:25},
        {...week,week:1,ordinal:52,fingerprint:'e'.repeat(64),rank:null,points:null}])
    }
    if (kind === 'player-matches') {
      expect(params.get('edition_id')).toBe(edition)
      return response([{...matches[0],player_b_id:scenario === 'foreign player' ? 'stranger' : pid}])
    }
    expect(url.pathname.endsWith('/ranking')).toBe(true)
    expect(params.get('ordinal')).toBe('53')
    return response([{edition_id:edition,completed_week:{season_index:1,week:1},qualification_points:5,main_points:20}],{
      schema_version:'gen2_managed_saved_ranking_contributions.v1',
      ranking_week:scenario === 'wrong week' ? {...week,week:1} : week,
      ranking_fingerprint:fingerprint,disciplinary_zero_count:0,rank:2,points:25,
    })
  })
  vi.stubGlobal('fetch',network)
  localStorage.setItem('squash-engine-language-v1','en')
  render(<LanguageProvider><ManagedSavedSport view={view} row={row} locked={false}/></LanguageProvider>)
  const user = userEvent.setup()
  const click = async (name:string) => user.click(await screen.findByRole('button',{name}))
  await click('Players in Saved world')
  await user.type(await screen.findByRole('searchbox'),'Cerny')
  await click('Search players')
  if (scenario === 'wrong query') {
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid Saved sport history')
    expect(screen.queryByText(/Černý/)).not.toBeInTheDocument()
    return
  }
  await click('Černý · first-id')
  expect(await screen.findByText('Not listed in this publication')).toBeInTheDocument()
  expect(screen.queryByRole('button',{name:'Points breakdown S2 · W1'})).not.toBeInTheDocument()
  await click('Points breakdown S2 · W2')
  if (scenario === 'wrong week') {
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid Saved ranking points breakdown')
    expect(screen.queryByText(/cup-2026/)).not.toBeInTheDocument()
    return
  }
  await click('Player matches · cup-2026')
  if (scenario === 'foreign player') {
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid Saved sport history')
    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
    return
  }
  expect(await screen.findByRole('checkbox')).toBeInTheDocument()
  await click('Back · Player’s Official ranking history')
  expect(screen.getByRole('region',{name:'Counted points breakdown'})).toHaveTextContent('cup-2026')
  await click('Back · Players in Saved world')
  expect(screen.getByRole('searchbox')).toHaveValue('Cerny')
  expect(network).toHaveBeenCalledTimes(5)
  await click('Clear filter')
  expect(await screen.findByRole('button',{name:'Next page'})).toBeInTheDocument()
  expect(screen.getByRole('searchbox')).toHaveValue('')
})

it('retains the submitted name on the next page and resets the offset for an empty result', async () => {
  const requests: [string | null,number][] = []
  vi.stubGlobal('fetch', (path: string) => {
    const params = new URL(path,'http://127.0.0.1').searchParams
    const q = params.get('q')
    const offset = Number(params.get('offset'))
    requests.push([q,offset])
    const total = q === 'Žďár' ? 31 : q ? 0 : 32
    const rows = Array.from({length:Math.min(30,total-offset)},(_,i) =>
      ({player_id:'id-' + (i+offset),display_name:'Žďár'}))
    return new Response(JSON.stringify({...envelope, schema_version:'gen2_managed_saved_sport_history.v1',
      kind:'players',edition_id:null,player_id:null,q:q ?? undefined,offset,total_rows:total,
      next_offset:offset+30 < total ? offset+30 : null,rows}),{headers:{'Content-Type':'application/json'}})
  })
  localStorage.setItem('squash-engine-language-v1','cs')
  render(<LanguageProvider><ManagedSavedSport view={view} row={row} locked={false}/></LanguageProvider>)
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Hráči v uloženém světě'}))
  await user.type(await screen.findByRole('searchbox'),'Žďár{Enter}')
  expect(await screen.findByText(/Výsledky hledání pro/)).toBeInTheDocument()
  await user.click(screen.getByRole('button',{name:'Další strana'}))
  expect(await screen.findByRole('button',{name:'Žďár · id-30'})).toBeInTheDocument()
  const field = screen.getByRole('searchbox')
  expect(field).toHaveValue('Žďár')
  await user.clear(field)
  await user.type(field,'nikdo{Enter}')
  expect(await screen.findByText('V této revizi hledání neodpovídá žádný hráč.')).toBeInTheDocument()
  expect(screen.queryByRole('button',{name:'Předchozí strana'})).not.toBeInTheDocument()
  expect(requests).toEqual([[null,0],['Žďár',0],['Žďár',30],['nikdo',0]])
})


it.each(['valid','foreign player','unranked award','future result'])('shows separately recorded player tournament results (%s)', async scenario => {
  const pid = 'history-player'
  const source = 'd'.repeat(64)
  const baseResult = (i:number) => ({
    edition_id:'edition-' + i, name:'Cup ' + i, player_id:pid,
    season_index:0,week:8-i,ranked:true,source_fingerprint:source,
    stage:'qualification_final' as string | null,wins:0,losses:1,
    qualification_points:0 as number | null,main_points:0 as number | null,
  })
  const results = [
    baseResult(0),
    {...baseResult(1), ranked:false, stage:'champion',wins:3,losses:0,main_points:null,qualification_points:null},
    {...baseResult(2), stage:null,wins:0,losses:0,main_points:null,qualification_points:null},
    baseResult(3),baseResult(4),
  ]
  if (scenario === 'foreign player') results[0] = {...results[0],player_id:'stranger'}
  if (scenario === 'future result') results[0] = {...results[0],season_index:1,week:3}
  if (scenario === 'unranked award') results[1] = {...results[1],main_points:0,qualification_points:0}
  const network = vi.fn((path:string) => {
    const params = new URL(path,'http://127.0.0.1').searchParams
    const kind = params.get('kind')
    const offset = Number(params.get('offset'))
    const response = (rows:unknown[], extra:Record<string,unknown> = {}) => new Response(JSON.stringify({
      ...envelope, schema_version:'gen2_managed_saved_sport_history.v1', offset,
      next_offset:null,total_rows:rows.length,kind,edition_id:params.get('edition_id'),
      player_id:params.get('player_id'),rows,...extra,
    }),{headers:{'Content-Type':'application/json'}})
    if (kind === 'players') return response([{player_id:pid,display_name:'Simulated history'}])
    expect(params.get('player_id')).toBe(pid)
    if (kind === 'player-publications') return response([])
    if (kind === 'player-matches') {
      expect(params.get('edition_id')).toBe('edition-1')
      return response([{...matches[0],player_a_id:pid,winner_player_id:pid}])
    }
    expect(kind).toBe('player-results')
    expect(params.get('limit')).toBe('4')
    return response(results.slice(offset,offset+4),{total_rows:5,next_offset:offset === 0 ? 4 : null})
  })
  vi.stubGlobal('fetch',network)
  localStorage.setItem('squash-engine-language-v1','en')
  render(<LanguageProvider><ManagedSavedSport view={view} row={row} locked={false}/></LanguageProvider>)
  const user = userEvent.setup()
  const click = async (name:string) => user.click(await screen.findByRole('button',{name}))
  await click('Players in Saved world')
  await click('Simulated history · history-player')
  await click('Confirmed tournament history')
  if (scenario !== 'valid') {
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid Saved sport history')
    expect(screen.queryByText('Cup 1')).not.toBeInTheDocument()
    return
  }
  const history = await screen.findByRole('region',{name:'Player tournament history'})
  expect(within(history).getByText('Unranked tournament')).toBeInTheDocument()
  expect(within(history).getByText('Ranking award not recorded')).toBeInTheDocument()
  expect(within(history).getByText('In draw · no recorded match')).toBeInTheDocument()
  expect(within(history).queryByRole('button',{name:'Player matches · Cup 2'})).not.toBeInTheDocument()
  expect(within(history).getAllByText(/Awarded points.*Qualifying: 0.*Main draw: 0/)).toHaveLength(2)
  await click('Player matches · Cup 1')
  expect(await screen.findByRole('checkbox')).toBeInTheDocument()
  await click('Back · Confirmed tournament history')
  await click('Next page')
  expect(await screen.findByText('Cup 4')).toBeInTheDocument()
  await click('Previous page')
  expect(await screen.findByText('Cup 1')).toBeInTheDocument()
  await click('Back · Player’s Official ranking history')
  await click('Back · Players in Saved world')
  expect(await screen.findByRole('button',{name:'Simulated history · history-player'})).toBeInTheDocument()
})


it.each(['valid','foreign','empty','duplicate','wrong-week','future-week','future-season'])('checks Saved unconfirmed matches (%s)', async scenario => {
  const foreign = scenario === 'foreign'
  const pid = 'history-player'
  const network = vi.fn((path:string) => {
    const params = new URL(path,'http://127.0.0.1').searchParams
    if (path.includes('/match-details?')) {
      const match = {
        ...matches[0],player_a_id:pid,winner_player_id:pid,season_index:0,week:5,
        sets_a:3,sets_b:0,termination_reason:'COMPLETED',rally_count:1,rally_offset:0,next_rally_offset:null,
        games:[{number:1,points_a:11,points_b:7,ended_by_retirement:false}],
        rallies:[{index:1,set:1,winner_player_id:pid,points_a:1,points_b:0,call:'POINT_AWARDED',event_hash:'e'.repeat(64)}],
      }
      return new Response(JSON.stringify({...envelope,schema_version:'gen2_managed_saved_match_details.v1',
        matches:[match]}),{headers:{'Content-Type':'application/json'}})
    }
    const kind = params.get('kind')
    const rows = kind === 'players' ? [{player_id:pid,display_name:'Simulated history'}]
      : kind === 'player-publications' ? [] : [{
        ...matches[0],player_a_id:foreign ? 'stranger' : pid,winner_player_id:foreign ? 'stranger' : pid,
        edition_id:'edition-open',edition_name:'Open Cup',slot:1,
        season_index:scenario === 'future-season' ? 2 : scenario === 'future-week' ? 1 : 0,
        week:scenario === 'future-season' ? 1 : scenario === 'future-week' ? 3 : 4,
        rally_count:scenario === 'empty' ? 0 : 1,
      }]
    const data = kind === 'player-open-matches' && scenario === 'duplicate' ? [...rows,...rows] : rows
    return new Response(JSON.stringify({...envelope,schema_version:'gen2_managed_saved_sport_history.v1',
      kind,edition_id:params.get('edition_id'),player_id:params.get('player_id'),offset:0,
      next_offset:null,total_rows:data.length,rows:data}),{headers:{'Content-Type':'application/json'}})
  })
  vi.stubGlobal('fetch',network)
  localStorage.setItem('squash-engine-language-v1','en')
  render(<LanguageProvider><ManagedSavedSport view={view} row={row} locked={false}/></LanguageProvider>)
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Players in Saved world'}))
  await user.click(await screen.findByRole('button',{name:'Simulated history · history-player'}))
  await user.click(await screen.findByRole('button',{name:'Matches in unconfirmed tournaments'}))
  if (foreign || scenario === 'empty' || scenario === 'duplicate' || scenario.startsWith('future-')) {
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid Saved sport history')
    expect(screen.queryByText(/Open Cup/)).not.toBeInTheDocument()
    return
  }
  expect(await screen.findByText(/Open Cup · S1 · W4 · Slot 1/)).toBeInTheDocument()
  expect(screen.getByRole('checkbox')).toBeInTheDocument()
  const query = new URL(network.mock.calls[2][0],'http://127.0.0.1').searchParams
  expect(query.get('kind')).toBe('player-open-matches')
  expect(query.get('player_id')).toBe(pid)
  expect(query.get('edition_id')).toBeNull()
  if (scenario === 'wrong-week') {
    await user.click(screen.getByRole('checkbox'))
    await user.click(screen.getByRole('button',{name:'Load selected match details (1/8)'}))
    expect(await screen.findByRole('alert')).toHaveTextContent('Saved match detail differs from the selected match')
    expect(screen.queryByRole('article')).not.toBeInTheDocument()
    return
  }
  await user.click(screen.getByRole('button',{name:'Back · Player’s Official ranking history'}))
  expect(screen.getByRole('button',{name:'Confirmed tournament history'})).toBeInTheDocument()
})


const historyView = {...view,run_calendar:{schema_version:'run_calendar.v1',weeks_per_year:52,
  season_start_year_week:1,start_year:2000,season_count:2}}

it.each(['valid','foreign','future','opening','shifted','wrong week','empty future','already pro','one transition'])('reads only recorded career events (%s)', async scenario => {
  const pid = 'history-player'
  const opening = scenario === 'opening' || scenario === 'empty future'
  const position = {ordinal:3,season_index:0,week:4}
  vi.stubGlobal('fetch', (path:string) => {
    const params = new URL(path,'http://127.0.0.1').searchParams
    const kind = params.get('kind')
    const rows = kind === 'players' ? [{player_id:pid,display_name:'Simulated history'}]
      : kind === 'player-publications' || opening ? [] : [{
        ...position, week:scenario === 'wrong week' ? 3 : 4, ordinal:scenario === 'future' ? 8 : 3, player_id:scenario === 'foreign' ? 'stranger' : pid,
        event:'turn_pro',source:'tour',command_id:'transition-4',source_fingerprint:'c'.repeat(64),
      }]
    const coverage = kind === 'player-lifecycle' ? {lifecycle_coverage:{
      as_of:scenario === 'shifted' || scenario === 'empty future' ? {...position,ordinal:4,week:5} : position, first_transition:opening ? null : {ordinal:1,season_index:0,week:2},
      last_transition:opening ? null : position, transition_count:opening ? 0 : scenario === 'one transition' ? 1 : 3,
      opening_professional:opening || scenario === 'already pro',
    }} : {}
    return new Response(JSON.stringify({...envelope,schema_version:'gen2_managed_saved_sport_history.v1',
      kind,edition_id:params.get('edition_id'),player_id:params.get('player_id'),offset:0,
      next_offset:null,total_rows:rows.length,rows,...coverage}),{headers:{'Content-Type':'application/json'}})
  })
  localStorage.setItem('squash-engine-language-v1','en')
  render(<LanguageProvider><ManagedSavedSport view={historyView} row={{...row,...position}} locked={false}/></LanguageProvider>)
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Players in Saved world'}))
  await user.click(await screen.findByRole('button',{name:'Simulated history · history-player'}))
  await user.click(await screen.findByRole('button',{name:'Player career events'}))
  if (scenario !== 'valid' && scenario !== 'opening') {
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.queryByRole('region',{name:'Recorded career events'})).not.toBeInTheDocument()
    return
  }
  const section = await screen.findByRole('region',{name:'Recorded career events'})
  expect(within(section).getByText(/Pre-Run history/)).toBeInTheDocument()
  if (opening) {
    expect(within(section).getByText(/Already professional at Run opening/)).toBeInTheDocument()
    expect(within(section).queryByRole('listitem')).not.toBeInTheDocument()
  } else {
    expect(within(section).getByRole('listitem')).toHaveTextContent('S1 · W4 · Turn Pro')
  }
  await user.click(screen.getByRole('button',{name:'Back · Player’s Official ranking history'}))
  expect(screen.getByRole('button',{name:'Player career events'})).toBeInTheDocument()
})


it.each(['valid','foreign','future','no improvement','empty future','wrong week','shifted','one publication'])('uses exact original ranking milestone publications (%s)', async scenario => {
  const pid = 'history-player'
  const first = {ordinal:0,season_index:0,week:1}
  const last = {ordinal:3,season_index:0,week:4}
  const fingerprint = 'c'.repeat(64)
  const rows = scenario === 'empty future' || scenario === 'one publication' ? [] : [
    {...last,week:scenario === 'wrong week' ? 3 : 4,ordinal:scenario === 'future' ? 8 : 3,player_id:scenario === 'foreign' ? 'stranger' : pid,
      fingerprint,rank:scenario === 'no improvement' ? 120 : 70, points:50,event:'new_recorded_best',first_top_rank:true},
    {...first,player_id:pid,fingerprint:'d'.repeat(64),rank:120,points:0,event:'first_recorded_rank',first_top_rank:false},
  ]
  const network = vi.fn((path:string) => {
    const params = new URL(path,'http://127.0.0.1').searchParams
    const kind = params.get('kind')
    const response = (data:Record<string,unknown>) => new Response(JSON.stringify({...envelope,offset:0,
      next_offset:null,...data}),{headers:{'Content-Type':'application/json'}})
    if (!kind) {
      expect(params.get('ordinal')).toBe('3')
      expect(params.get('player_id')).toBe(pid)
      return response({schema_version:'gen2_managed_saved_ranking_contributions.v1',
        player_id:pid,rank:70,points:50,ranking_week:{season_index:0,week:4},ranking_fingerprint:fingerprint,
        disciplinary_zero_count:0,total_rows:1,rows:[{edition_id:'historic-cup',completed_week:{season_index:0,week:3},
          qualification_points:0,main_points:50}]})
    }
    const selected = kind === 'players' ? [{player_id:pid,display_name:'Simulated history'}]
      : kind === 'player-publications' ? [] : rows
    return response({schema_version:'gen2_managed_saved_sport_history.v1',kind,edition_id:params.get('edition_id'),
      player_id:params.get('player_id'),total_rows:selected.length,rows:selected,
      ...(kind === 'player-ranking-milestones' ? {ranking_coverage:{as_of:scenario === 'shifted' || scenario === 'empty future'
        ? {...last,ordinal:4,week:5} : last,first_publication:first,
        last_publication:last,publication_count:scenario === 'one publication' ? 1 : 4,top_rank_threshold:100}} : {})})
  })
  vi.stubGlobal('fetch',network)
  localStorage.setItem('squash-engine-language-v1','en')
  render(<LanguageProvider><ManagedSavedSport view={historyView} row={{...row,...last}} locked={false}/></LanguageProvider>)
  const user = userEvent.setup()
  const click = async (name:string) => user.click(await screen.findByRole('button',{name}))
  await click('Players in Saved world')
  await click('Simulated history · history-player')
  await click('Ranking milestones')
  if (scenario !== 'valid') {
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid Saved ranking milestone evidence')
    return
  }
  const section = await screen.findByRole('region',{name:'Recorded ranking milestones'})
  expect(within(section).getByText(/New recorded career best · First recorded Top 100/)).toBeInTheDocument()
  expect(within(section).getByText(/First recorded rank/)).toBeInTheDocument()
  await click('Points breakdown S1 · W4')
  expect(await screen.findByRole('region',{name:'Counted points breakdown'})).toHaveTextContent('historic-cup')
  await click('Back · Player’s Official ranking history')
  expect(screen.getByRole('button',{name:'Ranking milestones'})).toBeInTheDocument()
})


it.each(['list','empty','slot','outcome','missing'])('rejects inconsistent Saved Entry publication (%s)', async scenario => {
  const publication = {season_index:1,week:2,slot:1,draw_outcome:null}
  const network = vi.fn((path:string, init?:RequestInit) => {
    expect(init?.method).toBe('GET')
    const params = new URL(path,'http://127.0.0.1').searchParams
    const kind = params.get('kind')
    const list = kind === 'entry-editions'
    const rows = list ? [{...publication,edition_id:'cup',name:'Cup',week:scenario === 'list' ? 3 : 2}] : []
    const detail = scenario === 'missing' ? null : {...publication,
      season_index:scenario === 'empty' ? 2 : 1,slot:scenario === 'slot' ? 2 : 1,
      draw_outcome:scenario === 'outcome' ? 'drawn' : null}
    const result = {...envelope,schema_version:'gen2_managed_saved_sport_history.v1',kind,
      edition_id:params.get('edition_id'),player_id:null,offset:0,next_offset:null,total_rows:rows.length,rows,
      ...(list ? {} : {entry_publication:detail})}
    return new Response(JSON.stringify(result),{headers:{'Content-Type':'application/json'}})
  })
  vi.stubGlobal('fetch',network)
  localStorage.setItem('squash-engine-language-v1','en')
  render(<LanguageProvider><ManagedSavedSport view={view} row={row} locked={false}/></LanguageProvider>)
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Published Entry lists'}))
  if (scenario !== 'list') await user.click(await screen.findByRole('button',{name:'Published applicants: Cup'}))
  const error = scenario === 'list' ? 'Invalid Saved sport history'
    : scenario === 'empty' ? 'Public Entry list does not match the Saved revision' : 'Saved Entry publication changed'
  expect(await screen.findByRole('alert')).toHaveTextContent(error)
  expect(screen.queryByText(/Published after slot/)).not.toBeInTheDocument()
  expect(network).toHaveBeenCalledTimes(scenario === 'list' ? 1 : 2)
})

it.each(['valid','fingerprint','week','season','total'])('pins the Saved ranking on return to page one (%s)', async scenario => {
  let calls = 0
  const network = vi.fn((path:string, init?:RequestInit) => {
    expect(init?.method).toBe('GET')
    const offset = Number(new URL(path,'http://127.0.0.1').searchParams.get('offset'))
    const back = ++calls === 3
    const total = back && scenario === 'total' ? 32 : 31
    const rows = Array.from({length:Math.min(30,total-offset)},(_,i) => ({
      player_id:'p' + (offset+i),display_name:'Ranked ' + (offset+i),rank:offset+i+1,points:100-offset-i,
    }))
    const result = {...envelope,schema_version:'gen2_managed_saved_ranking.v1',offset,rows,total_rows:total,
      next_offset:offset === 0 ? 30 : null,ranking_fingerprint:(back && scenario === 'fingerprint' ? 'd' : 'c').repeat(64),
      ranking_week:{season_index:back && scenario === 'season' ? 1 : 0,week:back && scenario === 'week' ? 2 : 1}}
    return new Response(JSON.stringify(result),{headers:{'Content-Type':'application/json'}})
  })
  vi.stubGlobal('fetch',network)
  localStorage.setItem('squash-engine-language-v1','en')
  render(<LanguageProvider><ManagedSavedSport view={view} row={row} locked={false}/></LanguageProvider>)
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Load Saved ranking'}))
  await user.click(await screen.findByRole('button',{name:'Next page'}))
  expect(await screen.findByText('Ranked 30')).toBeInTheDocument()
  await user.click(screen.getByRole('button',{name:'Previous page'}))
  if (scenario === 'valid') {
    expect(await screen.findByText('Ranked 0')).toBeInTheDocument()
  } else {
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid Saved ranking page')
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  }
  expect(network).toHaveBeenCalledTimes(3)
})

it.each(['valid','duplicate top','rank','ordinal','threshold','coverage','changed points','changed publication'])('checks the milestone page boundary (%s)', async scenario => {
  const pid = 'history-player'
  const at = (ordinal:number) => ({ordinal,season_index:0,week:ordinal+1})
  const selected = {...row,...at(31)}
  const rows = Array.from({length:31},(_,i) => ({
    ...at(31-i),player_id:pid,fingerprint:'e'.repeat(64),points:100-i,rank:70+i,
    event:i === 30 ? 'first_recorded_rank' : 'new_recorded_best',
    first_top_rank:i === 30 || (scenario === 'duplicate top' && i === 29),
  }))
  vi.stubGlobal('fetch',vi.fn((path:string) => {
    const offset = Number(new URL(path,'http://localhost').searchParams.get('offset'))
    return Response.json({...envelope,schema_version:'gen2_managed_saved_sport_history.v1',
      kind:'player-ranking-milestones',edition_id:null,player_id:pid,total_rows:31,offset,
      rows:rows.slice(offset,offset+30),next_offset:offset ? null : 30,
      ranking_coverage:{as_of:at(31),first_publication:at(0),last_publication:at(31),
        publication_count:offset && scenario === 'coverage' ? 31 : 32,
        top_rank_threshold:offset && scenario === 'threshold' ? 101 : 100}})
  }))
  const signal = new AbortController().signal
  const first = await inspectSavedSport(historyView,selected,'player-ranking-milestones',0,signal,pid)
  if (scenario === 'rank') rows[30].rank = 99
  if (scenario === 'ordinal') Object.assign(rows[30],at(2))
  const next = inspectSavedSport(historyView,selected,'player-ranking-milestones',30,signal,pid,{},first)
  if (scenario === 'valid' || scenario.startsWith('changed')) {
    const last = await next
    expect(last.rows).toEqual([rows[30]])
    if (scenario === 'changed points') rows[0].points++
    if (scenario === 'changed publication') rows[0].fingerprint = 'd'.repeat(64)
    const back = inspectSavedSport(historyView,selected,'player-ranking-milestones',0,signal,pid,{},last)
    if (scenario === 'valid') expect((await back).rows).toEqual(first.rows)
    else await expect(back).rejects.toThrow('Changed Saved ranking milestone evidence')
  } else await expect(next).rejects.toThrow('Invalid Saved ranking milestone evidence')
})
