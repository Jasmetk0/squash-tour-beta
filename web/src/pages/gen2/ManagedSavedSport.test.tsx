import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'

import type {TourView} from '../../api/calendarTour'
import type {ManagedSavedRow} from '../../api/gen2ManagedTour'
import {LanguageProvider} from '../../i18n/LanguageContext'
import {ManagedSavedSport} from './ManagedSavedSport'

const view = {run_id:'run',branch_id:'branch'} as TourView
const row = {revision_id:'saved',root:'a'.repeat(64)} as ManagedSavedRow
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

function mockSeason(wrongRoot=false) {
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
          ...matches.find(m => m.match_id === mid), season_index:0, week:4, sets_a:3, sets_b:0, termination_reason:'COMPLETED',
          games:[{number:1,points_a:11,points_b:7,ended_by_retirement:false}], rally_offset:offset, next_rally_offset:offset ? null : 50, rallies:Array.from({length:offset ? 1 : 50}, (_,i) => ({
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

it('loads selected Saved matches in one bounded GET and pages one match without dropping its siblings', async () => {
  const network = mockSeason()
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Saved tournaments'}))
  await user.click(await screen.findByRole('button',{name:'Confirmed matches'}))
  const boxes = await screen.findAllByRole('checkbox')
  for (const box of boxes.slice(0,8)) await user.click(box)
  expect(boxes[8]).toBeDisabled()
  await user.click(screen.getByRole('button',{name:'Load selected match details (8/8)'}))
  expect(await screen.findAllByRole('table')).toHaveLength(8)
  expect(screen.getAllByText('Game 1: 11 : 7')).toHaveLength(8)
  const detail = network.mock.calls.filter(([url]) => url.includes('/match-details'))
  expect(detail).toHaveLength(1)
  expect(new URL(detail[0][0],'http://127.0.0.1').searchParams.getAll('match_id')).toEqual(matches.slice(0,8).map(m => m.match_id))
  await user.click(screen.getAllByRole('button',{name:'Next rallies'})[0])
  const firstTable = screen.getAllByRole('table')[0]
  expect(await within(firstTable).findByRole('cell',{name:'51'})).toBeInTheDocument()
  expect(screen.getAllByRole('table')).toHaveLength(8)
  await user.click(screen.getByRole('button',{name:'Previous rallies'}))
  expect(await within(firstTable).findByRole('cell',{name:'50'})).toBeInTheDocument()
  await user.click(screen.getByRole('button',{name:'Saved tournaments'}))
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
})

it('rejects match details from a different selected Saved root before rendering rallies', async () => {
  mockSeason(true)
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Saved tournaments'}))
  await user.click(await screen.findByRole('button',{name:'Confirmed matches'}))
  await user.click((await screen.findAllByRole('checkbox'))[0])
  await user.click(screen.getByRole('button',{name:'Load selected match details (1/8)'}))
  expect(await screen.findByRole('alert')).toHaveTextContent('Invalid Saved match detail')
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
})

it.each([false,true])('binds points breakdown to selected publication (stale: %s)', async stale => {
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
          ranking_fingerprint:stale ? 'f'.repeat(64) : fingerprint,
          player_id:'player-1',points:20,rank:1,disciplinary_zero_count:0,
          rows:[{edition_id:'test-edition',completed_week:{season_index:0,week:4}, qualification_points:5,main_points:15}]}
      } else {
        response = {...common,schema_version:'gen2_managed_saved_ranking.v1',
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
  await user.click(await screen.findByRole('button',{name:'Points breakdown: First player'}))
  if (stale) {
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


it.each(['valid','foreign player','unranked award'])('shows separately recorded player tournament results (%s)', async scenario => {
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


it.each([false,true])('shows only this player’s Saved unconfirmed matches (foreign: %s)', async foreign => {
  const pid = 'history-player'
  const network = vi.fn((path:string) => {
    const params = new URL(path,'http://127.0.0.1').searchParams
    const kind = params.get('kind')
    const rows = kind === 'players' ? [{player_id:pid,display_name:'Simulated history'}]
      : kind === 'player-publications' ? [] : [{
        ...matches[0],player_a_id:foreign ? 'stranger' : pid,winner_player_id:foreign ? 'stranger' : pid,
        edition_id:'edition-open',edition_name:'Open Cup',season_index:0,week:4,slot:1,
      }]
    return new Response(JSON.stringify({...envelope,schema_version:'gen2_managed_saved_sport_history.v1',
      kind,edition_id:params.get('edition_id'),player_id:params.get('player_id'),offset:0,
      next_offset:null,total_rows:rows.length,rows}),{headers:{'Content-Type':'application/json'}})
  })
  vi.stubGlobal('fetch',network)
  localStorage.setItem('squash-engine-language-v1','en')
  render(<LanguageProvider><ManagedSavedSport view={view} row={row} locked={false}/></LanguageProvider>)
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Players in Saved world'}))
  await user.click(await screen.findByRole('button',{name:'Simulated history · history-player'}))
  await user.click(await screen.findByRole('button',{name:'Matches in unconfirmed tournaments'}))
  if (foreign) {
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
  await user.click(screen.getByRole('button',{name:'Back · Player’s Official ranking history'}))
  expect(screen.getByRole('button',{name:'Confirmed tournament history'})).toBeInTheDocument()
})


it.each(['valid','foreign','future','opening'])('reads only recorded career events (%s)', async scenario => {
  const pid = 'history-player'
  const opening = scenario === 'opening'
  const position = {ordinal:3,season_index:0,week:4}
  vi.stubGlobal('fetch', (path:string) => {
    const params = new URL(path,'http://127.0.0.1').searchParams
    const kind = params.get('kind')
    const rows = kind === 'players' ? [{player_id:pid,display_name:'Simulated history'}]
      : kind === 'player-publications' || opening ? [] : [{
        ...position, ordinal:scenario === 'future' ? 8 : 3, player_id:scenario === 'foreign' ? 'stranger' : pid,
        event:'turn_pro',source:'tour',command_id:'transition-4',source_fingerprint:'c'.repeat(64),
      }]
    const coverage = kind === 'player-lifecycle' ? {lifecycle_coverage:{
      as_of:position, first_transition:opening ? null : {ordinal:1,season_index:0,week:2},
      last_transition:opening ? null : position, transition_count:opening ? 0 : 3, opening_professional:opening,
    }} : {}
    return new Response(JSON.stringify({...envelope,schema_version:'gen2_managed_saved_sport_history.v1',
      kind,edition_id:params.get('edition_id'),player_id:params.get('player_id'),offset:0,
      next_offset:null,total_rows:rows.length,rows,...coverage}),{headers:{'Content-Type':'application/json'}})
  })
  localStorage.setItem('squash-engine-language-v1','en')
  render(<LanguageProvider><ManagedSavedSport view={view} row={row} locked={false}/></LanguageProvider>)
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Players in Saved world'}))
  await user.click(await screen.findByRole('button',{name:'Simulated history · history-player'}))
  await user.click(await screen.findByRole('button',{name:'Player career events'}))
  if (scenario === 'foreign' || scenario === 'future') {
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


it.each(['valid','foreign','future','no improvement'])('uses exact original ranking milestone publications (%s)', async scenario => {
  const pid = 'history-player'
  const first = {ordinal:0,season_index:0,week:1}
  const last = {ordinal:3,season_index:0,week:4}
  const fingerprint = 'c'.repeat(64)
  const rows = [
    {...last,ordinal:scenario === 'future' ? 8 : 3,player_id:scenario === 'foreign' ? 'stranger' : pid,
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
      ...(kind === 'player-ranking-milestones' ? {ranking_coverage:{as_of:last,first_publication:first,
        last_publication:last,publication_count:4,top_rank_threshold:100}} : {})})
  })
  vi.stubGlobal('fetch',network)
  localStorage.setItem('squash-engine-language-v1','en')
  render(<LanguageProvider><ManagedSavedSport view={view} row={row} locked={false}/></LanguageProvider>)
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
