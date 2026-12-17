import {cleanup, render, screen, within, waitFor} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {afterEach, describe, expect, it, vi} from 'vitest'

import type {TourView} from '../../api/calendarTour'
import {readPostDrawSelectors} from '../../api/gen2ManagedPostDrawReview'
import {ManagedPostDrawReview} from './ManagedPostDrawReview'

const hash = (value:string) => value.repeat(64)
const editionId = 'synthetic-portfolio-a'
const draw = {main:{slots:[{slot_index:1, player_id:'a', entrant_kind:'player', placeholder_id:null},
  {slot_index:2, player_id:null, entrant_kind:'qualifier_placeholder', placeholder_id:'q'}]}}
const view = {run_id:'r-1',branch_id:'b-1',saved_head_revision_id:'same',saved:true,players:[
  {player_id:'a',name:'Direct Player'}, {player_id:'b',name:'Qualifier'}, {player_id:'c',name:'First on List'}],
  state:{editions:[{edition:{edition_id:editionId},draw}]}} as TourView
const selector = {editionId, slots:[1,2], draw:hash('d'), savedRoot:hash('a')}
const valid = {
  schema_version:'gen2_post_draw_withdrawal_review.v1', run_id:'r-1', branch_id:'b-1', saved_revision_id:'same',
  saved_root:selector.savedRoot, edition_id:editionId, draw_fingerprint:selector.draw, edition_authority_fingerprint:hash('a'),
  physical_main_slot:{index:1,player_id:'a',entrant_kind:'player',placeholder_id:null},
  replacement_cutoff:{schema_version:'tournament_player_replacement_cutoff.v2',run_id:'r-1',branch_id:'b-1',
    event_id:editionId,player_id:'a',draw_type:'main',status:'replacement_open',played_matches:[]},
  disposition:'availability_and_policy_required', qualification_status:'qualification_order_bound',
  lucky_loser_order:{schema_version:'tournament_lucky_loser_order.v1',run_id:'r-1',branch_id:'b-1',event_id:editionId,
    draw_authority_fingerprint:selector.draw,candidates:[{player_id:'c',priority_ordinal:1,qualification_round_reached:2,tournament_ranking:6}]},
  review_fingerprint:hash('b'), can_execute:false, draw_freeze_inferred:false, availability_evaluated:false,
}
const reply = (data = valid, snapshot = 'position') => new Response(JSON.stringify(data), {status:200,
  headers:{'Content-Type':'application/json','X-Gen2-Managed-Snapshot':snapshot}})
const panel = (snapshot = 'position', tour = view) =>
  <ManagedPostDrawReview view={tour} snapshot={snapshot} selector={selector} cs={false} />

afterEach(() => {cleanup();vi.unstubAllGlobals()})

describe('Managed Admin post-draw review', () => {
  it('only reads the selected authenticated identity and explains unknown availability and eligibility', async () => {
    const fetch = vi.fn(async () => reply())
    vi.stubGlobal('fetch',fetch)
    const user = userEvent.setup()
    render(panel())
    expect(fetch).not.toHaveBeenCalled()
    await user.selectOptions(screen.getByLabelText('Main Draw slot'),'1')
    await user.click(screen.getByRole('button',{name:'Read verified slot status'}))
    expect(await screen.findByText(/First on List.*Qualification round 2.*ranking 6/)).toBeInTheDocument()
    expect(screen.getByText(/eligibility, availability, and Draw freeze are not verified/)).toBeInTheDocument()
    const group = screen.getByRole('group',{name:'Post-draw withdrawal review (read only)'})
    expect(within(group).getAllByRole('button')).toHaveLength(1)
    expect(fetch).toHaveBeenCalledExactlyOnceWith(
      '/admin/gen2/runs/r-1/branches/b-1/calendar-tour/post-draw-withdrawal-review?expected_revision_id=same&edition_id='
      + editionId + '&expected_draw_fingerprint=' + selector.draw + '&physical_slot_index=1',
      expect.objectContaining({method:'GET',body:undefined}))
  })

  it('discards a late reply on slot change and a visible reply on a snapshot change', async () => {
    let finish!: (response:Response) => void
    const fetch = vi.fn().mockImplementationOnce(() => new Promise(resolve => {finish = resolve}))
      .mockImplementation(() => Promise.resolve(reply()))
    vi.stubGlobal('fetch',fetch)
    const user = userEvent.setup()
    const {rerender} = render(panel())
    await user.selectOptions(screen.getByLabelText('Main Draw slot'),'1')
    await user.click(screen.getByRole('button',{name:'Read verified slot status'}))
    const cancellation = fetch.mock.calls[0][1].signal as AbortSignal
    await user.selectOptions(screen.getByLabelText('Main Draw slot'),'2')
    expect(cancellation.aborted).toBe(true)
    finish(reply())
    await waitFor(() => expect(screen.queryByText(/First on List/)).not.toBeInTheDocument())
    await user.selectOptions(screen.getByLabelText('Main Draw slot'),'1')
    await user.click(screen.getByRole('button',{name:'Read verified slot status'}))
    expect(await screen.findByText(/First on List/)).toBeInTheDocument()
    rerender(panel('new position',{...view,saved_head_revision_id:'new'}))
    expect(screen.getByLabelText('Main Draw slot')).toHaveValue('')
    expect(screen.queryByText(/First on List/)).not.toBeInTheDocument()
  })

  it.each([
    ['wrong branch', {...valid,branch_id:'b-2'}, 'position'],
    ['wrong revision', {...valid,saved_revision_id:'old'}, 'position'],
    ['wrong edition', {...valid,edition_id:'synthetic-portfolio-b'}, 'position'],
    ['wrong Draw', {...valid,draw_fingerprint:hash('c')}, 'position'],
    ['wrong slot', {...valid,physical_main_slot:{...valid.physical_main_slot,index:2}}, 'position'],
    ['wrong cutoff component', {...valid,replacement_cutoff:{...valid.replacement_cutoff,draw_type:'qualification'}}, 'position'],
    ['wrong snapshot', valid,'stale'],
    ['executable', {...valid,can_execute:true},'position'],
    ['implied freeze', {...valid,draw_freeze_inferred:true},'position'],
  ])('does not present a response with %s', async (_title, body, snapshot) => {
    vi.stubGlobal('fetch',vi.fn(async () => reply(body,snapshot)))
    render(panel())
    const user = userEvent.setup()
    await user.selectOptions(screen.getByLabelText('Main Draw slot'),'1')
    await user.click(screen.getByRole('button',{name:'Read verified slot status'}))
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not verify')
    expect(screen.queryByText(/First on List/)).not.toBeInTheDocument()
  })

  it('accepts only authenticated selectors aligned to the Saved Draw', () => {
    const proof = {saved_root:selector.savedRoot,editions:{[editionId]:{draw_fingerprint:selector.draw,physical_main_slots:[1,2]}}}
    expect(readPostDrawSelectors(proof,view)).toEqual([selector])
    expect(readPostDrawSelectors(undefined,view)).toEqual([])
    expect(() => readPostDrawSelectors(proof,{...view,saved:false})).toThrow()
    proof.editions[editionId].physical_main_slots = [2,1]
    expect(() => readPostDrawSelectors(proof,view)).toThrow()
  })
})
