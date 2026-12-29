import {cleanup, render, screen} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest'
import {MemoryRouter} from 'react-router-dom'

import {readDeferredSeasons} from '../../api/gen2ClosedSeasons'
import type {TourView} from '../../api/calendarTour'
import type {TourProfile} from '../../api/gen2Managed'
import {LanguageProvider} from '../../i18n/LanguageContext'
import {ManagedTourCareer} from './ManagedTourCareer'

const run = 'managed-native', branch = 'timeline-1', position = 'server-position'
const root = `/admin/gen2/runs/${run}/branches/${branch}/calendar-tour`
const profile: TourProfile = {id:'synthetic', kind:'tour', label:'Synthetic', edition_id:'old-cup', entry_count:2,
  adoption_schema:'native_qmain_adoption.v2'}
const owner = {run_id:run, branch_id:branch, saved_head_revision_id:'head', draft_version:0,
  checkpoint_fingerprint:'1'.repeat(64), tour_fingerprint:'2'.repeat(64)}
const calendar = {schema_version:'run_calendar.v1', weeks_per_year:52, season_start_year_week:1, start_year:2030, season_count:3}
const deferred = {schema_version:'gen2_deferred_history.v2', complete:false, seasons:[
  {season_index:0, editions:[{edition_id:'old-cup', name:'Old Cup', week:{season_index:0, week:4}}]},
  {season_index:1, editions:[{edition_id:'this-cup', name:'This Cup', week:{season_index:1, week:2}}]}]}
const view = {...owner, schema_version:'calendar_tour_inspection.v1', saved:true, can_initialize:false,
  players:[{player_id:'alex',name:'Alex',status:'active'},{player_id:'bo',name:'Bo',status:'active'}],
  transition_blockers:[], season_transition_blockers:[], saved_completed_seasons:[0], edition_evidence:{}, next_slot:null,
  deferred_history:deferred, state:{week:{calendar, season_index:1, week:3}, editions:[], transitions:[], rankings:[
    {week:{season_index:1,week:3}, policy:{best_n:15,policy_id:'native'}, rows:[
      {rank:1,player_id:'alex',points:2,counted_results:[]},{rank:2,player_id:'bo',points:1,counted_results:[]}]}]}}
const detail = {...owner, schema_version:'gen2_closed_history.v1', editions:deferred.seasons[0].editions, contributions:{},
  edition_evidence:{'old-cup':{matches:[{match_id:'old-cup:R1', slot:3, player_a_id:'alex', player_b_id:'gone',
    winner_player_id:'gone', rally_count:77}], results:[{player_id:'gone', main_points:10, qualification_points:2}],
    group_tie_decisions:[{case:{group_index:2, player_ids:['alex','gone']}, ordered_player_ids:['gone','alex'], admin_reason:'Checked'}]}}}
const json = (value:unknown, snapshot = position, status = 200) => new Response(JSON.stringify(value), {status,
  headers:{'Content-Type':'application/json','X-Gen2-Managed-Snapshot':snapshot}})

async function openSeason(answer:() => Response) {
  const network = vi.fn((route:string) => Promise.resolve(route === root ? json(view) : answer()))
  vi.stubGlobal('fetch', network)
  render(<MemoryRouter><LanguageProvider><ManagedTourCareer run={run} branch={branch} profile={profile}/></LanguageProvider></MemoryRouter>)
  // The current season is listed first; none of its matches is read without a click.
  expect(await screen.findByRole('button', {name:'W2 · This Cup'})).toBeInTheDocument()
  await userEvent.selectOptions(screen.getByLabelText('Season'), '0')
  expect(network).toHaveBeenCalledTimes(1)
  await userEvent.click(screen.getByRole('button', {name:'W4 · Old Cup'}))
  return network
}

describe('finished tournaments on demand', () => {
  beforeEach(() => {localStorage.clear(); localStorage.setItem('squash-engine-language-v1','en')})
  afterEach(() => {cleanup(); vi.unstubAllGlobals()})

  it('reads one Edition only after it is opened and does not offer that Edition again', async () => {
    const network = await openSeason(() => json(detail))
    expect(await screen.findByText('Alex : gone')).toBeInTheDocument()
    expect(screen.getByText('Played matches: 1')).toBeInTheDocument()
    expect(screen.getByText('Rallies: 77')).toBeInTheDocument()
    expect(screen.getByText('gone: 12')).toBeInTheDocument()
    expect(screen.getByText('(qualifying 2, main 10)')).toBeInTheDocument()
    expect(screen.getByRole('list', {name:'Decided group ties: Old Cup'})).toHaveTextContent('Group 2: gone, Alex. Reason: Checked')
    expect(screen.getByText(/selected tournament is finished/)).toBeInTheDocument()
    expect(network.mock.calls.map(call => call[0])).toEqual([root, root + '/closed-history?edition_id=old-cup'])
    expect(screen.getByRole('button', {name:/Adopt ranked field/})).toBeDisabled()
  })

  it('totals only the selected evidence, including different opponents in the same slot', async () => {
    const row = detail.edition_evidence['old-cup']
    const other = { ...row.matches[0], match_id:'old-cup:R2', player_a_id:'first', player_b_id:'second',
      winner_player_id:'first', rally_count:53 }
    const network = await openSeason(() => json({...detail, edition_evidence:{
      'old-cup':{...row, matches:[...row.matches, other]},
    }}))
    expect(await screen.findByText('Played matches: 2')).toBeInTheDocument()
    expect(screen.getByText('Rallies: 130')).toBeInTheDocument()
    expect(network).toHaveBeenCalledTimes(2)
  })

  it.each([
    {match_id:'old-cup:R1'}, {rally_count:-1}, {rally_count:1.5}, {rally_count:Number.MAX_SAFE_INTEGER},
    {winner_player_id:'missing'}, {player_a_id:'gone'}, {slot:0},
  ])('does not present a total for inconsistent match evidence %j', async changes => {
    const row = detail.edition_evidence['old-cup']
    const other = { ...row.matches[0], match_id:'old-cup:R2', slot:4, ...changes }
    await openSeason(() => json({...detail, edition_evidence:{
      'old-cup':{...row, matches:[...row.matches, other]},
    }}))
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid match history')
    expect(screen.queryByText(/Played matches:|Rallies:/)).not.toBeInTheDocument()
  })

  it.each([
    ['another server position', () => json(detail, 'later-position')],
    ['another Saved head', () => json({...detail, saved_head_revision_id:'other'})],
    ['another Edition', () => json({...detail, edition_evidence:{other:detail.edition_evidence['old-cup']}})],
    ['damaged history', () => json({detail:{message:'Blob does not inflate'}}, position, 409)],
  ])('shows an error and no matches for %s', async (_, answer) => {
    await openSeason(answer)
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.queryByText('Alex : gone')).not.toBeInTheDocument()
  })

  it('keeps the selected tournament on the page after it finishes in the current season', async () => {
    const evidence = {'this-cup':detail.edition_evidence['old-cup']}
    const network = vi.fn((route:string) => Promise.resolve(
      route === root ? json(view) : json({...detail, editions:deferred.seasons[1].editions, edition_evidence:evidence})))
    vi.stubGlobal('fetch', network)
    render(<MemoryRouter><LanguageProvider><ManagedTourCareer run={run} branch={branch}
      profile={{...profile, edition_id:'this-cup'}}/></LanguageProvider></MemoryRouter>)
    expect(await screen.findByText('Played matches: 1')).toBeInTheDocument()
    expect(screen.getByText('Rallies: 77')).toBeInTheDocument()
    expect(screen.getByRole('heading', {name:'Tournament points'})).toBeInTheDocument()
    expect(screen.queryByText(/selected tournament is finished/)).not.toBeInTheDocument()
    expect(network.mock.calls.map(call => call[0])).toEqual([root, root + '/closed-history?edition_id=this-cup'])
  })

  it('points to the list when the selected finished tournament cannot be read', async () => {
    const network = vi.fn((route:string) => Promise.resolve(
      route === root ? json(view) : json({detail:{message:'Blob does not inflate'}}, position, 409)))
    vi.stubGlobal('fetch', network)
    render(<MemoryRouter><LanguageProvider><ManagedTourCareer run={run} branch={branch}
      profile={{...profile, edition_id:'this-cup'}}/></LanguageProvider></MemoryRouter>)
    expect(await screen.findByText(/selected tournament is finished/)).toBeInTheDocument()
    expect(screen.queryByText(/Played matches/)).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', {name:'W2 · This Cup'}))
    expect(await screen.findByRole('alert')).toBeInTheDocument()
  })

  it('accepts a server without the option and refuses an inconsistent list', () => {
    const tour = (value:unknown) => ({...view, deferred_history:value}) as unknown as TourView
    expect(readDeferredSeasons(tour(undefined))).toEqual([])
    expect(readDeferredSeasons(tour({...deferred, complete:true, seasons:[]}))).toEqual([])
    const [season] = deferred.seasons
    for (const wrong of [{...deferred, complete:true}, {...deferred, seasons:[]}, {...deferred, seasons:[season, season]},
      {...deferred, seasons:[{...season, season_index:1}]}, {...deferred, schema_version:'gen2_deferred_history.v1'}, null])
      expect(() => readDeferredSeasons(tour(wrong))).toThrow()
  })
})
