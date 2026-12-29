import {describe,expect,it} from 'vitest'
import type {TourView} from './calendarTour'
import {isATPTemplateSlot,readATPFinals} from './gen2ATPFinals'
import {denseATPId} from './gen2ATPDense'

const calendar={schema_version:'run_calendar.v1',start_year:2030,weeks_per_year:52,season_start_year_week:1,season_count:3}
const now={calendar,week:48,season_index:1}
function field(s:number,drawn:boolean){
  const race=Array.from({length:11},(_,i)=>({player_id:'P-'+(i+1),rank:i+1,race_points:10-i}))
  const participants=[...race.slice(0,7),race[9]].map((r,i)=>({
    player_id:r.player_id,seed:i+1,race_rank:r.rank,race_points:r.race_points,
    qualification_source:i===7?'direct_entry':'race',direct_entry_event_ids:i===7?['synthetic-open-'+s+'-1']:[],
  }))
  return {edition_id:'synthetic-finals-'+s,cutoff_week:{...now,season_index:s},
    race,participants,draw_status:drawn?'draw_saved':'admission_saved'}
}
const read=(active:ReturnType<typeof field>[])=>readATPFinals({finals_reservations:active},now,'finals-draw',true)

describe('Saved synthetic ATP Finals in a mixed portfolio',()=>{
  it('pins W51 and the correct season of the W13 feeder for a dense field',()=>{
    const w51={...now,week:51}
    const fields=[field(0,true),field(1,false)]
    const readDense=()=>readATPFinals({finals_reservations:fields},w51,'finals-draw',true,denseATPId)
    expect(readDense).toThrow()
    fields.forEach((f,i)=>{
      f.cutoff_week.week=51
      f.participants[7].direct_entry_event_ids=['synthetic-wave-'+(i+1)+'-13-large']
    })
    expect(readDense()[1].seats[7].direct).toBe('synthetic-wave-2-13-large')
    fields[1].participants[7].direct_entry_event_ids=['synthetic-wave-1-13-large']
    expect(readDense).toThrow()
  })
  it('uses the second saved cutoff and leaves the direct qualifier in the published position',()=>{
    const first=field(0,true)
    expect(readATPFinals({finals_reservations:[first]},now,'finals-admission',true)).toHaveLength(1)
    const result=read([first,field(1,false)])
    expect(result.map(r=>r.drawn)).toEqual([true,false])
    expect(result[1].seats[7]).toEqual({seed:8,playerId:'P-10',points:1,rank:10,direct:'synthetic-open-1-1'})
    expect(()=>read([first])).toThrow()
    expect(()=>read([first,field(1,true)])).toThrow()
    expect(()=>readATPFinals({finals_reservations:[first,field(1,false)]},now,'finals-admission',true)).toThrow()
    expect(()=>readATPFinals({finals_reservations:[first,field(1,true)]},{...now,week:47},undefined,true)).toThrow()
    expect(()=>readATPFinals({finals:first},now,'finals-draw',true)).toThrow()
  })
  it('orders all seeds by Race rank, even when the displayed seed numbers still form 1–8',()=>{
    const changed=field(1,false)
    const [a,b]=changed.participants
    changed.participants.splice(0,2,{...b,seed:1},{...a,seed:2})
    expect(()=>read([field(0,true),changed])).toThrow()
  })
  it('allows Race replacements only for players publicly passed over at cutoff',()=>{
    const first=field(0,true)
    const current=field(1,false)
    const last=current.participants[7]
    last.qualification_source='race'
    last.direct_entry_event_ids=[]
    const skipped=(rank:number)=>({player_id:'P-'+rank,reason:'retired'})
    const check=(...passed_over:unknown[])=>read([first,{...current,passed_over} as typeof current])
    expect(()=>read([first,current])).toThrow()
    expect(()=>check(skipped(8))).toThrow()
    expect(()=>check(skipped(9),skipped(8))).toThrow()
    expect(check(skipped(8),skipped(9))[1].seats[7].rank).toBe(10)
    expect(()=>check({...skipped(8),reason:'unknown'},skipped(9))).toThrow()
    // A retired feeder champion can appear below the Race boundary.
    expect(check(skipped(8),skipped(9),skipped(11))[1].seats).toHaveLength(8)
  })
  it('excludes participants, unrelated players and extra past-cutoff omissions',()=>{
    const current=field(1,false)
    for (const id of ['P-1','P-10','someone-else','P-11']) {
      const omitted={...current,passed_over:[{player_id:id,reason:'retired'}]}
      expect(()=>read([field(0,true),omitted])).toThrow()
    }
  })
  it('withholds inconsistent seeds, source, status, race and clocks',()=>{
    for (const change of [
      (f:ReturnType<typeof field>)=>{f.participants.pop()},
      (f:ReturnType<typeof field>)=>{f.participants[0].seed=2},
      (f:ReturnType<typeof field>)=>{f.participants[0].race_points++},
      (f:ReturnType<typeof field>)=>{f.participants[7].direct_entry_event_ids=['synthetic-open-0-1']},
      (f:ReturnType<typeof field>)=>{f.participants[7].qualification_source='race'},
      (f:ReturnType<typeof field>)=>{f.participants[1]={...f.participants[0],seed:2}},
      (f:ReturnType<typeof field>)=>{f.race[9].player_id=f.race[10].player_id},
      (f:ReturnType<typeof field>)=>{f.cutoff_week.calendar={...calendar,season_count:2}},
      (f:ReturnType<typeof field>)=>{f.cutoff_week.week=47},
      (f:ReturnType<typeof field>)=>{f.draw_status='finished'},
      (f:ReturnType<typeof field>)=>{f.edition_id='synthetic-finals-0'},
    ]){
      const f=field(1,false)
      change(f)
      expect(()=>read([field(0,true),f])).toThrow()
    }
  })
  it('retains the single-season field through publication',()=>{
    const at={calendar:{...calendar,season_count:2},week:11,season_index:0}
    const one=field(0,true)
    one.participants[7].direct_entry_event_ids=['synthetic-template-open']
    const finals={...one,edition_id:'synthetic-finals',cutoff_week:at}
    expect(readATPFinals({},at,'finals-admission',true)).toEqual([])
    expect(readATPFinals({finals},{...at,week:12},undefined,true)[0].seats).toHaveLength(8)
    expect(()=>readATPFinals({},{...at,week:12},undefined,true)).toThrow()
    expect(()=>readATPFinals({finals_reservations:[finals]},at,undefined,true)).toThrow()
  })
})

const eid='synthetic-open-1-0'
const w9={...now,week:9}
const active={edition:{edition_id:eid},draw:{main:{}},result_confirmed:false,
  canonical_binding:{schedule:{qualification:[{week:w9,slot:1}],main:[{week:{...w9,week:10},slot:3}]}}}
const match={match_id:'Q-1',edition_id:eid,completed:false}
const next={number:1,remaining:1,matches:[match]}
const state={week:w9,editions:[active]}
function playable(s:unknown,n:unknown){
  return isATPTemplateSlot({state:s,next_slot:n} as TourView,[])
}
it('offers only a live, nonempty slot belonging to a drawn Edition in the current week',()=>{
  expect(playable(state,next)).toBe(true)
  expect(playable({...state,week:{...w9,week:10}},{...next,number:3})).toBe(true)
  expect(playable(state,{...next,matches:[]})).toBe(false)
  expect(playable(state,{...next,matches:[{...match,completed:true}]})).toBe(false)
  expect(playable(state,{...next,matches:[match,match],remaining:2})).toBe(false)
  expect(playable(state,{...next,matches:[{...match,edition_id:'synthetic-centre'}]})).toBe(false)
  expect(playable(state,{...next,number:3})).toBe(false)
  expect(playable({...state,week:{...w9,season_index:0}},next)).toBe(false)
  expect(playable({...state,editions:[{...active,result_confirmed:true}]},next)).toBe(false)
  expect(playable({...state,editions:[{...active,draw:null}]},next)).toBe(false)
})
it('requires the current Finals field, Saved draw and current week for a group slot',()=>{
  const id='synthetic-finals-1',row={edition:{edition_id:id,week:now},draw:{topology:{group_slots:Array(8).fill({})}}}
  const view={state:{week:now,editions:[row]},next_slot:{...next,matches:[{...match,edition_id:id}]}} as unknown as TourView
  const fields=readATPFinals({finals_reservations:[field(0,true),field(1,true)]},now,undefined,true)
  expect(isATPTemplateSlot(view,fields)).toBe(true)
  expect(isATPTemplateSlot(view,fields.slice(0,1))).toBe(false)
  expect(isATPTemplateSlot(view,read([field(0,true),field(1,false)]))).toBe(false)
})
