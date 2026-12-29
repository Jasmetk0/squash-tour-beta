import {describe,expect,it} from 'vitest'
import type {TourEdition} from './calendarTour'
import {readATPReplacements} from './gen2ATPReplacements'

const id='synthetic-centre'
const hash='f'.repeat(64)
const holder=(n:number,pid:string)=>({
  slot_index:n,idealized_slot_number:2*n-1,player_id:pid,entrant_kind:'player',entry_status:'lucky_loser',
  seed_number:null,placeholder_id:null,is_seed_protected:false,lucky_loser_placeholder_id:'LL'+n,
})
function example(){
  const seats=[
    {withdrawn:'A',replacement:'C',elimination_match_id:'Q2.L',vacancy_fingerprint:hash,
      previous:{slot_index:1,idealized_slot_number:1,player_id:'A',entrant_kind:'player',placeholder_id:null,
        seed_number:1,is_seed_protected:true}},
    {withdrawn:'B',replacement:'D',elimination_match_id:'Q1.L',vacancy_fingerprint:hash,
      previous:{slot_index:2,idealized_slot_number:3,player_id:null,entrant_kind:'qualifier_placeholder',placeholder_id:'Q1',
        seed_number:null,is_seed_protected:false}},
  ]
  const sections=[['B','D'],['C','E']].map((players,i)=>({
    section_id:'Q'+(i+1),slots:players.map(player_id=>({player_id})),nodes:[{node_id:'Q'+(i+1)+'.L'}],
  }))
  return {
    edition:{edition_id:id},
    draw:{event_id:id,generated_by_command_id:'repair',qualification_sections:sections,
      main:{slots:[holder(1,'C'),holder(2,'D')]}},
    canonical_binding:{
      main_repair:{schema_version:'frozen_template_seats.v1',command_id:'repair',
        previous_draw:hash,preview_fingerprint:hash,seats},
      draw_input:{event_id:id,direct_main_player_ids:['A'],main_seed_player_ids:['A'],qualification_player_ids:['B','C','D','E']},
    },
  }
}
const read=(value:unknown)=>readATPReplacements([value as TourEdition])

describe('Saved replacements in a synthetic ATP draw',()=>{
  it('distinguishes a former seed and a qualifier, showing both unseeded LL positions',()=>{
    expect(read(example())).toEqual([
      {editionId:id,slot:1,label:'LL1',withdrawn:'A',replacement:'C',section:'Q2',previousSeed:1},
      {editionId:id,slot:2,label:'LL2',withdrawn:'B',replacement:'D',section:'Q1',qualifier:'Q1'},
    ])
    expect(read({edition:{edition_id:id},draw:null})).toEqual([])
  })
  it('rejects a missing repair, reused slot, seed inheritance or an unrelated Q loss',()=>{
    const change:((r:ReturnType<typeof example>)=>void)[]=[
      r=>{Reflect.deleteProperty(r.canonical_binding,'main_repair')},
      r=>{r.draw.main.slots[0].is_seed_protected=true},
      r=>{Object.assign(r.draw.main.slots[0],{seed_number:1})},
      r=>{r.draw.main.slots.reverse()},
      r=>{r.draw.main.slots[1].idealized_slot_number=5},
      r=>{r.canonical_binding.main_repair.seats[0].elimination_match_id='Q1.L'},
      r=>{r.canonical_binding.main_repair.seats[0].withdrawn='D'},
      r=>{r.canonical_binding.main_repair.seats[1].previous.placeholder_id='Q2'},
      r=>{r.canonical_binding.main_repair.seats[1].previous.slot_index=1},
      r=>{r.canonical_binding.main_repair.seats.pop()},
      r=>{r.draw.generated_by_command_id='unrelated'},
    ]
    for(const apply of change){
      const e=example()
      apply(e)
      expect(()=>read(e)).toThrow()
    }
  })
})
