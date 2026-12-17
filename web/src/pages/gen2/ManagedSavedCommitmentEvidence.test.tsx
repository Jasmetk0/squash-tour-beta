import {act, cleanup, render, screen} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {afterEach, expect, it, vi} from 'vitest'

import type {TourView} from '../../api/calendarTour'
import type {PostDrawSelector} from '../../api/gen2ManagedPostDrawReview'
import {
  inspectSavedCommitment,
  readSavedCommitmentCandidates,
  type SavedCommitmentCandidate,
} from '../../api/gen2ManagedSavedCommitment'
import {ManagedSavedCommitmentEvidence} from './ManagedSavedCommitmentEvidence'

const A = 'edition-a', B = 'edition-b', player = 'player-x', snap = 'snapshot'
const digest = (digit:string) => digit.repeat(64)
const root = digest('1')
const week = {season_index:0,week:9,calendar:{
  schema_version:'run_calendar.v1',weeks_per_year:52,season_start_year_week:1,start_year:2030,season_count:2,
}}

function makeView() {
  const edition = (edition_id:string,q:number[],main:number[]) => ({
    edition:{edition_id,week},draw:{main:{slots:[{player_id:player,slot_index:1}]}},
    canonical_binding:{draw_input:{qualification_player_ids:[]},
      schedule:{schema_version:'native_canonical_round_schedule.v1',qualification:q,main}},
  })
  return {run_id:'run',branch_id:'branch',saved:true,saved_head_revision_id:'saved',
    state:{week,editions:[edition(A,[5,6],[7,8]),edition(B,[1,2],[5,6])]},
  } as unknown as TourView
}

const selectors:PostDrawSelector[] = [
  {editionId:A,savedRoot:root,draw:digest('2'),slots:[1]},
  {editionId:B,savedRoot:root,draw:digest('3'),slots:[1]},
]
const capability = {
  schema_version:'gen2_saved_commitment_review_capability.v1',saved_revision_id:'saved',saved_root:root,
  rows:[{player_id:player,editions:[A,B],reason:'potential_schedule_overlap',timing:'final_commitment',warning_position:[6,2]}],
}
const candidate = () => readSavedCommitmentCandidates(capability,makeView(),selectors,[6,2])[0]
const scope = (item:SavedCommitmentCandidate) => ({
  schema_version:'gen2_saved_commitment_review.v1',run_id:'run',branch_id:'branch',saved_revision_id:'saved',
  saved_root:root,player_id:player,saved_application_position:[6,2],
  source:{edition_id:B,draw_fingerprint:item.source.selector.draw,scheduled_start_position:[8,1],
    edition_authority_fingerprint:digest('4'),known_unplayed_match:{match_id:'source-match',draw_type:'main',round:1,position:[8,5]}},
  target:{edition_id:A,draw_fingerprint:item.target.selector.draw,scheduled_start_position:[8,5],
    edition_authority_fingerprint:digest('5'),known_unplayed_match:{match_id:'target-match',draw_type:'qualification',round:1,position:[8,5]}},
  same_known_match_slot:true,collision_position:[8,5],conditional_declaration_verified:false,
  travel_evaluated:false,can_withdraw:false,can_assign_sanction:false,review_fingerprint:digest('6'),
})
const json = (body:unknown, snapshot=snap) => new Response(JSON.stringify(body),{headers:{
  'Content-Type':'application/json','X-Gen2-Managed-Snapshot':snapshot,
}})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

it('only advertises exact current Saved W52 evidence and orders the source by the real schedule, not Edition ID', () => {
  const view = makeView()
  expect(candidate().source.selector.editionId).toBe(B)
  expect(candidate().target.selector.editionId).toBe(A)
  expect(readSavedCommitmentCandidates(undefined,view,selectors,[6,2])).toEqual([])
  expect(readSavedCommitmentCandidates(capability,{...view,saved:false},selectors,[6,2])).toEqual([])
  expect(readSavedCommitmentCandidates(capability,view,[selectors[0]],[6,2])).toEqual([])
  expect(readSavedCommitmentCandidates(capability,view,selectors,[6,1])).toEqual([])
  expect(readSavedCommitmentCandidates(capability,view,[selectors[0],{...selectors[1],savedRoot:digest('9')}],[6,2]))
    .toEqual([])
  const other = makeView()
  other.state!.editions[1].edition.week = {...week,week:10}
  expect(readSavedCommitmentCandidates(capability,other,selectors,[6,2])).toEqual([])
  const notDrawn = makeView()
  notDrawn.state!.editions[0].draw!.main!.slots[0].player_id = 'someone-else'
  expect(readSavedCommitmentCandidates(capability,notDrawn,selectors,[6,2])).toEqual([])
})

it('displays the exact known shared slot and uses GET scoped to the current Saved pair', async () => {
  const item = candidate()
  const transport = vi.fn((url:string, init:RequestInit) => {
    const uri = new URL(url,window.location.origin)
    expect(uri.pathname).toBe('/admin/gen2/runs/run/branches/branch/calendar-tour/saved-commitment-review')
    expect(Object.fromEntries(uri.searchParams)).toEqual({expected_revision_id:'saved',player_id:player,
      source_edition_id:B,target_edition_id:A,expected_source_draw:digest('3'),expected_target_draw:digest('2')})
    expect(init).toMatchObject({method:'GET',cache:'no-store'})
    expect(init.body).toBeUndefined()
    return json({...scope(item),hidden_underlying_diagnosis:'not for rendering'})
  })
  vi.stubGlobal('fetch',transport)
  render(<ManagedSavedCommitmentEvidence view={makeView()} snapshot={snap} candidate={item} cs={false}/>)
  await userEvent.click(screen.getByRole('button',{name:'Check exact match slots'}))
  expect(await screen.findByText(/Actual shared known slot: S1 W9 · slot 5/)).toBeInTheDocument()
  expect(screen.queryByText('not for rendering')).not.toBeInTheDocument()
  expect(screen.getAllByRole('button')).toHaveLength(1)
})

it('reports different known slots as no travel proof, and an unbound match as unknown', async () => {
  const item = candidate(), body = scope(item)
  const transport = vi.fn()
    .mockReturnValueOnce(json({...body,same_known_match_slot:false,collision_position:null,
      target:{...body.target,known_unplayed_match:{match_id:'target-match',draw_type:'main',round:1,position:[8,7]}}}))
    .mockReturnValueOnce(json({...body,same_known_match_slot:null,collision_position:null,
      target:{...body.target,known_unplayed_match:null}}))
  vi.stubGlobal('fetch',transport)
  render(<ManagedSavedCommitmentEvidence view={makeView()} snapshot={snap} candidate={item} cs={false}/>)
  await userEvent.click(screen.getByRole('button',{name:'Check exact match slots'}))
  expect(await screen.findByText(/Known slots differ; this does not establish travel feasibility/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button',{name:'Check exact match slots'}))
  expect(await screen.findByText('At least one match slot is not yet known.')).toBeInTheDocument()
  expect(screen.queryByText(/Known slots differ/)).not.toBeInTheDocument()
})

it('rejects stale snapshot, altered proof scope, invented slot and any implied authority', async () => {
  const item = candidate(), body = scope(item)
  for (const [invalid,snapshot] of [
    [body,'changed'], [{...body,player_id:'other'},snap], [{...body,saved_root:digest('9')},snap],
    [{...body,target:{...body.target,draw_fingerprint:digest('9')}},snap],
    [{...body,can_assign_sanction:true},snap], [{...body,travel_evaluated:true},snap],
    [{...body,source:{...body.source,known_unplayed_match:{...body.source.known_unplayed_match,position:[8,6]}}},snap],
    [{...body,same_known_match_slot:false},snap],
  ] as const) {
    vi.stubGlobal('fetch',vi.fn(() => json(invalid,snapshot)))
    await expect(inspectSavedCommitment(makeView(),snap,item)).rejects.toThrow('does not match')
  }
})

it('aborts in-flight evidence on a changed Saved position and clears prior results on player changes', async () => {
  const item = candidate(), body = scope(item)
  let release:((value:Response) => void)|undefined
  let signal:AbortSignal|undefined
  const mock = vi.fn((_:string,init:RequestInit) => {
    signal = init.signal ?? undefined
    return new Promise<Response>(resolve => {release = resolve})
  })
  vi.stubGlobal('fetch',mock)
  const view = makeView()
  const {rerender} = render(<ManagedSavedCommitmentEvidence view={view} snapshot={snap} candidate={item} cs={false}/>)
  await userEvent.click(screen.getByRole('button',{name:'Check exact match slots'}))
  rerender(<ManagedSavedCommitmentEvidence view={{...view,saved_head_revision_id:'new'}} snapshot="new" candidate={item} cs={false}/>)
  expect(signal?.aborted).toBe(true)
  await act(async () => {release?.(json(body))})
  expect(screen.queryByText(/Actual shared known slot/)).not.toBeInTheDocument()

  mock.mockResolvedValueOnce(json(body))
  rerender(<ManagedSavedCommitmentEvidence view={view} snapshot={snap} candidate={item} cs={false}/>)
  await userEvent.click(screen.getByRole('button',{name:'Check exact match slots'}))
  expect(await screen.findByText(/Actual shared known slot/)).toBeInTheDocument()
  rerender(<ManagedSavedCommitmentEvidence view={view} snapshot={snap} candidate={{...item,player_id:'new-player'}} cs={false}/>)
  expect(screen.queryByText(/Actual shared known slot/)).not.toBeInTheDocument()
})
