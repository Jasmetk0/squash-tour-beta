import {fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {afterEach,describe,expect,it,vi} from 'vitest'

import {denseATPId} from '../../api/gen2ATPDense'
import {offerWindow,openingSite,readField,previewLLOffers, type Answer} from '../../api/gen2ATPLuckyLosers'
import type {ManagedTour} from '../../api/gen2ManagedTour'
import {ManagedATPLuckyLosers} from './ManagedATPLuckyLosers'
import {useManagedOperation} from './managedOperation'

const head = 'test-head', hash = 'a'.repeat(64), snapshot = 'b'.repeat(64)
const context = {run_id:'local-copy',branch_id:'fork',saved_head_revision_id:head,event_id:openingSite}
const scope = {...context,order_fingerprint:hash,field_fingerprint:'c'.repeat(64)}
const seq = (count:number)=>Array.from({length:count},(_,i)=>i+1)

function example() {
  const sections = seq(4).map(n=>({
    section_id:'Q'+n,slots:[3,1,2,4].map((i,index)=>({slot_index:index+1,player_id:'P'+n+i})),
    nodes:seq(3).map(i=>({node_id:'Q'+n+'N'+i,round_number:i===3?2:1,round_sequence:i===3?n:2*(n-1)+i,
      source_top:i===3?'winner:Q'+n+'N1':'slot:'+(2*i-1),
      source_bottom:i===3?'winner:Q'+n+'N2':'slot:'+(2*i)})),
  }))
  const slots = seq(32).map(n=>({
    slot_index:n,entrant_kind:n<=24?'player':n<=28?'qualifier_placeholder':'bye',
    player_id:n<=24?'M'+n:null,placeholder_id:n>24&&n<=28?'Q'+(n-24):null,seed_number:n<=8?n:null,
  }))
  const occupants = slots.slice(0,28).map((s,i)=>({
    player_id:s.player_id??'P'+(i-23)+'4',physical_slot_index:s.slot_index,
    seed_number:s.seed_number,section_id:s.placeholder_id,
  }))
  const candidates = [3,1,2].flatMap(i=>seq(4).map(n=>({
    player_id:'P'+n+i,elimination_match_id:'Q'+n+'N'+i,elimination_result_fingerprint:hash,
    qualification_round_reached:i===3?2:1,
  }))).map((p,i)=>({...p,priority_ordinal:i+1,tournament_ranking:17+i}))
  const field = {...scope,schema_version:'managed_atp_ll_options.v1',main_window:3,qualification_windows:2,
    occupants,candidates}
  const edition = {edition:{edition_id:openingSite},draw:{main:{slots},qualification_sections:sections},
    canonical_binding:{draw_input:{schema_version:'tournament_draw_input_authority.v14',event_id:openingSite}}}
  const tour = {view:{...context,saved:true,state:{slot_cursor:2,week:{season_index:0,week:1},editions:[edition]}},
    snapshot,importedW52:'ready',templateProfile:{id:denseATPId}} as unknown as ManagedTour
  const responses = candidates.map(({player_id},i)=>({
    player_id,status:(i===0?'declined':i===1?'unavailable':'available') as Answer,
  }))
  const withdrawals = ['M1','P14']
  const seats = withdrawals.map((id,i)=>({
    placeholder_id:'LL'+(i+1),physical_slot_index:i?25:1,withdrawn_player_id:id,vacated_seed_number:i?null:1,
    replacement_player_id:candidates[i+2].player_id,priority_ordinal:i+3,skipped:candidates.slice(0,i+2).map(p=>p.player_id),
  }))
  const review = {...scope,schema_version:'managed_atp_ll_preview.v1',seats,command_id:'atp-ll-'+hash,
    effective_draw:hash,preview_fingerprint:'d'.repeat(64),offers:{
      schema_version:'managed_atp_ll_offers.v1',event_id:openingSite,expected_saved_head:head,
      field_fingerprint:field.field_fingerprint,order_fingerprint:hash,responses,withdrawals,
    }}
  return {tour,field,review,withdrawals,responses,edition}
}
function answer(data:unknown,token=snapshot) {
  return new Response(JSON.stringify(data),{headers:{'Content-Type':'application/json','X-Gen2-Managed-Snapshot':token}})
}
afterEach(()=>vi.unstubAllGlobals())

describe('Saved W1 offers',()=>{
  it('only offers the original synthetic draw after the second shared slot',()=>{
    const {tour,field,edition} = example()
    expect(readField(tour,field)).toBe(field)
    for (const cursor of [0,1,2,3]) {
      Object.assign(tour.view.state!,{slot_cursor:cursor})
      expect(!!offerWindow(tour)).toBe(cursor===2||cursor===3)
    }
    expect(offerWindow({...tour,pendingPortfolioEntry:{} as never})).toBeUndefined()
    expect(offerWindow({...tour,templateProfile:undefined})).toBeUndefined()
    expect(offerWindow({...tour,importedW52:'saved_ancestry_required'})).toBeUndefined()
    tour.view.saved = false
    expect(offerWindow(tour)).toBeUndefined()
    tour.view.saved = true
    tour.view.state!.week.week = 2
    expect(offerWindow(tour)).toBeUndefined()
    tour.view.state!.week.week = 1
    Object.assign(edition.canonical_binding,{main_repair:{}})
    expect(offerWindow(tour)).toBeUndefined()
  })

  it('rejects changed local ownership or another saved bracket',()=>{
    const {tour,field} = example()
    for (const changes of [{run_id:'sporting-owner'},{sporting_run_id:'foreign'},{branch_id:'sibling'},{saved_head_revision_id:'other'},
      {event_id:'synthetic-side'},{order_fingerprint:null},{field_fingerprint:'a'},{main_window:2},
      {qualification_windows:3},{occupants:field.occupants.slice(1)},{candidates:[]}]){
      expect(()=>readField(tour,{...field,...changes})).toThrow()
    }
  })

  it('rejects a switched first-round match inside one Q section',()=>{
    const {tour,field} = example()
    const a=field.candidates[4], b=field.candidates[8]
    const first=a.elimination_match_id
    a.elimination_match_id=b.elimination_match_id
    b.elimination_match_id=first
    expect(()=>readField(tour,field)).toThrow()
  })

  it('rejects two tournament ranks matching across Q rounds',()=>{
    const {tour,field} = example()
    field.candidates[4].tournament_ranking = field.candidates[0].tournament_ranking
    expect(()=>readField(tour,field)).toThrow()
  })

  it('distinguishes global round order from the local Q section slot numbers',()=>{
    const {tour,field,edition} = example()
    const last=edition.draw.qualification_sections[3].nodes
    expect(last.map(node=>node.round_sequence)).toEqual([7,8,4])
    expect(readField(tour,field)).toBe(field)
    last[2].round_sequence=1
    expect(()=>readField(tour,field)).toThrow()
    last[2].round_sequence=4
    last[1].source_top='slot:1'
    expect(()=>readField(tour,field)).toThrow()
  })

  it('rejects two finalists advancing from the same first-round match',()=>{
    const {tour,field} = example()
    field.candidates[0].player_id = 'P12'
    field.candidates.splice(8,1)
    field.candidates.forEach((c,i)=>c.priority_ordinal=i+1)
    expect(()=>readField(tour,field)).toThrow()
  })

  it('checks physical positions, Q sections, loss identity and order',()=>{
    const {tour,field} = example()
    for (const changes of [{physical_slot_index:20},{player_id:'M2'},{seed_number:null},{section_id:'Q1'}]){
      const copy=structuredClone(field)
      Object.assign(copy.occupants[0],changes)
      expect(()=>readField(tour,copy)).toThrow()
    }
    for (const changes of [{player_id:'P14'},{player_id:'P21'},{elimination_match_id:'Q1N3'},
      {priority_ordinal:1},{qualification_round_reached:1},{tournament_ranking:3},{elimination_result_fingerprint:'-'}]){
      const copy=structuredClone(field)
      Object.assign(copy.candidates[1],changes)
      expect(()=>readField(tour,copy)).toThrow()
    }
  })

  it('binds the review to the order of withdrawals and every response',async()=>{
    const {tour,field,review,responses,withdrawals} = example()
    const signal = new AbortController().signal
    const preview = ()=>previewLLOffers(tour,field,withdrawals,responses,signal)
    const send = vi.fn()
    vi.stubGlobal('fetch',send)
    for (const changes of [{withdrawals:[...withdrawals].reverse()},{responses:responses.slice(1)},
      {responses:responses.map(r=>({...r,status:'available'}))},{expected_saved_head:'old'}]){
      send.mockResolvedValueOnce(answer({...review,offers:{...review.offers,...changes}}))
      await expect(preview()).rejects.toThrow()
    }
    for (const changes of [{placeholder_id:'LL3'},{physical_slot_index:5},{priority_ordinal:1},
      {vacated_seed_number:null},{replacement_player_id:'P13'},{skipped:[]}]){
      const other = structuredClone(review)
      Object.assign(other.seats[0],changes)
      send.mockResolvedValueOnce(answer(other))
      await expect(preview()).rejects.toThrow()
    }
    send.mockResolvedValueOnce(answer(review,'wrong-position'))
    await expect(preview()).rejects.toThrow()
  })
})

describe('Manual Lucky Loser offers',()=>{
  function exercise(stale=false) {
    const sample = example()
    const {tour,field,review} = sample
    const uncertain = vi.fn(), onDraft=vi.fn(), setOpen=vi.fn()
    const send = vi.fn().mockResolvedValueOnce(answer(field)).mockResolvedValueOnce(stale
      ? new Response('{"detail":"Stale Saved"}',{status:409}) : answer(review))
    vi.stubGlobal('fetch',send)
    function Screen(){
      const operation=useManagedOperation()
      return <ManagedATPLuckyLosers current={tour} cs={false} names={new Map()} locked={operation.busy}
        operation={operation} setOpen={setOpen} onDraft={onDraft} onUncertain={uncertain}/>
    }
    render(<Screen/>)
    expect(send).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button',{name:/Review Lucky Loser offers/}))
    return {...sample,send,uncertain,onDraft,setOpen}
  }

  it('requests a reload after a stale preview and never submits a confirmation',async()=>{
    const {send,uncertain,onDraft,responses}=exercise(true)
    const drop = await screen.findByLabelText('Add withdrawal')
    fireEvent.change(drop,{target:{value:'M1'}})
    within(screen.getByRole('table')).getAllByRole('combobox').forEach((select,i)=>{
      fireEvent.change(select,{target:{value:responses[i].status}})
    })
    fireEvent.click(screen.getByText('Preview Lucky Loser places'))
    await waitFor(()=>expect(uncertain).toHaveBeenCalledTimes(1))
    expect(send).toHaveBeenCalledTimes(2)
    expect(onDraft).not.toHaveBeenCalled()
    expect(screen.queryByText('Confirm Lucky Loser places')).toBeNull()
  })

  it('starts blank, requires all replies, distinguishes prior offers and never retries a lost receipt',async()=>{
    const {send,uncertain,onDraft,responses,review,withdrawals}=exercise()
    const drop = await screen.findByLabelText('Add withdrawal')
    expect(drop).toHaveValue('')
    expect(send.mock.calls[0][0]).toBe(
      '/admin/gen2/runs/local-copy/branches/fork/calendar-tour/atp-lucky-losers?expected_revision_id='+head)
    withdrawals.forEach(value=>fireEvent.change(drop,{target:{value}}))
    const preview = screen.getByText('Preview Lucky Loser places')
    const fields = within(screen.getByRole('table')).getAllByRole('combobox')
    expect(fields).toHaveLength(12)
    fields.forEach((select,i)=>{
      expect(preview).toBeDisabled()
      expect(select).toHaveValue('')
      fireEvent.change(select,{target:{value:responses[i].status}})
    })
    expect(preview).toBeEnabled()
    fireEvent.click(preview)
    const confirm = await screen.findByText('Confirm Lucky Loser places')
    expect(screen.getByText('LL1 · position 1')).toBeInTheDocument()
    expect(screen.getByText('LL2 · position 25')).toBeInTheDocument()
    expect(screen.getByText(/P33 \(already assigned\)/)).toBeInTheDocument()
    expect(drop).toBeDisabled()
    expect(send).toHaveBeenCalledTimes(2)
    expect(JSON.parse(send.mock.calls[1][1].body)).toEqual(review.offers)
    expect(send.mock.calls[1][1].headers['X-Gen2-Managed-Snapshot']).toBe(snapshot)
    send.mockRejectedValueOnce(new Error('Lost receipt'))
    fireEvent.click(confirm)
    await waitFor(()=>expect(uncertain).toHaveBeenCalledTimes(1))
    expect(send).toHaveBeenCalledTimes(3)
    expect(JSON.parse(send.mock.calls[2][1].body)).toEqual({
      offers:review.offers,explicit_confirmation:true,expected_preview_fingerprint:review.preview_fingerprint,
    })
    expect(onDraft).not.toHaveBeenCalled()
  })

  it('allows cancellation with no posts and blocks fallback to external players',async()=>{
    const {send,setOpen}=exercise()
    const drop = await screen.findByLabelText('Add withdrawal')
    fireEvent.change(drop,{target:{value:'P14'}})
    for (const select of within(screen.getByRole('table')).getAllByRole('combobox'))
      fireEvent.change(select,{target:{value:'unavailable'}})
    expect(screen.getByText(/External reserves/)).toBeInTheDocument()
    expect(screen.getByText('Preview Lucky Loser places')).toBeDisabled()
    fireEvent.click(screen.getByText('Close without changes'))
    expect(setOpen).toHaveBeenLastCalledWith(false)
    expect(send).toHaveBeenCalledTimes(1)
  })
})
