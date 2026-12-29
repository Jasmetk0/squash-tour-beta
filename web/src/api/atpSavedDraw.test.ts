// @vitest-environment node
import {describe,expect,it} from 'vitest'
import {savedDrawReceipt,scheduleReceipt,syntheticKnockout} from '../test/atpKnockoutFixture'
import {atpScheduleDigest,proposeSchedule,reviewKnockout} from './atpKnockoutSchedule'
import {verifyATPSavedDraw} from './atpSavedDraw'

async function scenario(){
  const data=await syntheticKnockout(),entry=data.entries[0]
  const check=await reviewKnockout(data.run_calendar,entry)
  if(typeof check==='string')throw new Error(check)
  const request=proposeSchedule(data,entry,check,['2','4','1','5','9'])!
  const {preview_fingerprint:stamp}=await scheduleReceipt(data,request)
  const valid=await savedDrawReceipt(data,request,stamp)
  return {valid,check,verify:(input:unknown)=>verifyATPSavedDraw(input,data,check,request,stamp)}
}

describe('Saved feeder checks',()=>{
  it('links all scheduled rounds with eight unique first-round players and two non-played nodes',async()=>{
    const {valid,check,verify}=await scenario()
    expect(check.rounds).toEqual({qualification:[4,2],main:[2,2,1]})
    const result=await verify(valid)
    expect([result.mainSeeds,result.qSeeds,result.qWildCards]).toEqual([2,2,0])
    expect(result.template).toBe(valid.initial_template.edition.template_fingerprint)
    expect(result.pairs).toHaveLength(4)
    expect(result.pairs[1]).toEqual({id:'atp_2030_synthetic:qualification:Q1:R1-N2',left:'a1',right:'b1'})
    expect(result.byes).toEqual(['atp_2030_synthetic:main:R1-N1','atp_2030_synthetic:main:R1-N4'])
    expect(result.receipt).toBe(valid.review_fingerprint)
  })
  it('rejects a rehashed reference to the wrong field, seats, input schema or seeding rule',async()=>{
    const {valid,verify}=await scenario()
    const {review_fingerprint,initial_template:shape,...rest}=valid
    for(const delta of [
      {edition:{...shape.edition,edition_id:'another'}},{template:{...shape.template,main_seeds:1}},
      {template:{...shape.template,qualification_seed_policy:'template-count.v2'}},
      {template:{...shape.template,qualification_wild_cards:2}},{qualification_master_seed_count:4},
      {template:{...shape.template,qualification_sections:[3,5]}},{initial_draw_input_schema:'tournament_draw_input_authority.v14'},
      {initial_entry_capacity:{...shape.initial_entry_capacity,bye_slots:0}},{qualification_byes:[1,1]},
      {blockers:['Q_MASTER_COUNT_CONFLICT']},{sporting_execution_ready:true},
    ]){
      const projection={...shape,...delta}
      const body={...rest,initial_template:projection,template_projection_fingerprint:await atpScheduleDigest(projection)}
      await expect(verify({...body,review_fingerprint:await atpScheduleDigest(body)})).rejects.toThrow()
    }
  })
  it('rejects a stale or unrelated proposal even when the response is rehashed',async()=>{
    const {valid,verify}=await scenario()
    const {review_fingerprint,...original}=valid
    await expect(verify({...valid,review_fingerprint:'0'.repeat(64)})).rejects.toThrow()
    for(const delta of [{run_id:'other'},{branch_id:'other'},{occurrence_id:'other'},{saved_head_revision_id:'new'},
      {profile_fingerprint:'f'.repeat(64)},{source_content_hash:''},{schedule_preview:'c'.repeat(64)},
      {qualification_blocking_main:false},{sporting_execution_ready:true},{run_mutated:true},{readiness_scope:'execution'},
      {feeder_plan_fingerprint:null},{match_plan:{...original.match_plan,draw_fingerprint:'e'.repeat(64)}}]){
      const raw={...original,...delta}
      await expect(verify({...raw,review_fingerprint:await atpScheduleDigest(raw)})).rejects.toThrow()
    }
    await expect(verify({schema_version:'saved_atp_scheduled_feeder_preview.v1'})).rejects.toThrow()
  })
  it('rejects missing and repeated matches, byes, players, changed positions and phase counts',async()=>{
    const {valid,verify}=await scenario()
    const changes:((item:typeof valid)=>void)[]=[
      x=>{x.match_plan.bye_match_ids.pop()},
      x=>{x.match_plan.bye_match_ids[1]=x.match_plan.bye_match_ids[0]},
      x=>{x.match_plan.bye_match_ids[1]=x.match_plan.matches[10].match_id},
      x=>{const a=x.match_plan.matches[6],b=x.match_plan.matches[8];[a.match_id,b.match_id]=[b.match_id,a.match_id]},
      x=>{const a=x.match_plan.matches[8],b=x.match_plan.bye_match_ids;[a.match_id,b[0]]=[b[0],a.match_id]},
      x=>{x.match_plan.matches[6].match_id='unrelated:main:R1-N3'},
      x=>{x.match_plan.matches.pop()},
      x=>{x.match_plan.matches[1].match_id=x.match_plan.matches[0].match_id},
      x=>{x.match_plan.matches[0].round_number=2},
      x=>{x.match_plan.matches[3].position.slot++},
      x=>{x.match_plan.matches[5].draw_type='main'},
      x=>{x.match_plan.schedule_fingerprint='e'.repeat(64)},
      x=>{x.match_plan.sporting_execution_ready=true},
      x=>{x.opening_pairs[1].player_ids[1]='a0'},
      x=>{x.opening_pairs[1].player_ids[1]='a1'},
      x=>{x.opening_pairs[2].match_id=x.match_plan.matches[10].match_id},
      x=>{x.opening_pairs.pop()},
    ]
    for(const change of changes){
      const clone=structuredClone(valid)
      change(clone)
      const {match_plan:{fingerprint,...p},review_fingerprint,...fields}=clone
      const raw={...fields,match_plan:{...p,fingerprint:await atpScheduleDigest(p)}}
      await expect(verify({...raw,review_fingerprint:await atpScheduleDigest(raw)})).rejects.toThrow()
    }
  })
})
