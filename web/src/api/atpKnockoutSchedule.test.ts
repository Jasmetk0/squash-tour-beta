// @vitest-environment node
import {describe,expect,it} from 'vitest'
import {atpScheduleDigest,proposeSchedule,reviewKnockout,verifyScheduleReceipt} from './atpKnockoutSchedule'
import {scheduleReceipt,syntheticKnockout} from '../test/atpKnockoutFixture'

const slots=['2','4','1','5','9']
async function ready(){
  const catalog=await syntheticKnockout(),entry=catalog.entries[0]
  const check=await reviewKnockout(catalog.run_calendar,entry)
  if(typeof check==='string')throw new Error(check)
  const request=proposeSchedule(catalog,entry,check,slots)!
  return {catalog,entry,check,request}
}

describe('Saved W52 knockout review',()=>{
  it('requires explicit slots for every physical round and keeps each phase on its own week',async()=>{
    const {catalog,entry,check,request}=await ready()
    expect(check.matches).toBe(11)
    const {qualification,main}=request.schedule
    expect(qualification.map(s=>[s.week.week,s.slot])).toEqual([[5,2],[5,4]])
    expect(main.map(s=>[s.week.week,s.slot])).toEqual([[6,1],[6,5],[6,9]])
    expect([...qualification,...main].every(s=>s.week.calendar===catalog.run_calendar)).toBe(true)
    for(const input of [slots.slice(1),[...slots,'10'],['2','4','2','1','9'],
      ...['','+1','0','01','-1','1.0','4','8','1e1',' 1','9007199254740993'].map(n=>[n,...slots.slice(1)])])
      expect(proposeSchedule(catalog,entry,check,input)).toBeNull()
    expect(proposeSchedule({...catalog,entries:[]},entry,check,slots)).toBeNull()
    expect(proposeSchedule(catalog,entry,{...check,profile:'b'.repeat(64)},slots)).toBeNull()
    const same={...check,main:check.qualification}
    expect(proposeSchedule(catalog,entry,same,slots)).toBeNull()
  })
  it('distinguishes a missing window, an offset, a split season and a wrong table',async()=>{
    const {catalog,entry}=await ready()
    const c=catalog.run_calendar!,q=entry.qualification_calendar_projection!
    expect(await reviewKnockout(undefined,entry)).toBe('clock')
    expect(await reviewKnockout(c,{...entry,qualification_calendar_projection:undefined})).toBe('dates')
    expect(await reviewKnockout(c,{...entry,qualification_calendar_projection:{...q,run_ordinals:undefined}})).toBe('outside')
    expect(await reviewKnockout(c,{...entry,qualification_calendar_projection:{...q,run_ordinals:[5]}})).toBe('clock')
    expect(await reviewKnockout(c,{...entry,profile:{...entry.profile,byes:3}})).toBe('shape')
    expect(await reviewKnockout(c,{...entry,knockout_award_review:{}})).toBe('awards')
    expect(await reviewKnockout(c,{...entry,profile_fingerprint:'f'.repeat(64)})).toBe('awards')
    const shifted={...c,start_year:2029,season_start_year_week:6}
    expect(await reviewKnockout(shifted,{...entry,
      qualification_calendar_projection:{...q,run_ordinals:[51],run_weeks:[{season_index:0,season_week:52}]},
      calendar_projection:{...entry.calendar_projection,run_ordinals:[52],
        run_weeks:[{season_index:1,season_week:1,calendar_year:2030,year_week:6}]},
    })).toBe('split')
    const other=structuredClone(entry)
    other.profile.main_points!.champion=100
    expect(await reviewKnockout(c,other)).toBe('shape')
  })
  it('rejects a rehashed projection that drops, duplicates or changes a physical award',async()=>{
    const {catalog,entry}=await ready()
    const body=entry.knockout_award_review as {projection:{canonical_point_distribution:{stage:string;points:number}[]}}
    const [first,second,...rest]=body.projection.canonical_point_distribution
    for (const list of [[],[first,first,...rest],[first,{...second,points:9},...rest],[first,second,...rest,second]]){
      const projection={...body.projection,canonical_point_distribution:list}
      const review:Record<string,unknown>={...body,projection,projection_fingerprint:await atpScheduleDigest(projection)}
      delete review.review_fingerprint
      review.review_fingerprint=await atpScheduleDigest(review)
      expect(await reviewKnockout(catalog.run_calendar,{...entry,knockout_award_review:review})).toBe('awards')
    }
  })
  it('checks the returned proposal, Saved scope, source dates and both fingerprints',async()=>{
    const {catalog,entry,check,request}=await ready()
    const verify=(r:unknown)=>verifyScheduleReceipt(r,catalog,entry,request,check)
    const response=await scheduleReceipt(catalog,request)
    expect(await verify(response)).toBe(response.preview_fingerprint)
    await expect(verify({...response,preview_fingerprint:'0'.repeat(64)})).rejects.toThrow()
    const other=proposeSchedule(catalog,entry,check,['2','3','1','5','9'])!
    await expect(verify(await scheduleReceipt(catalog,other))).rejects.toThrow()
    for(const changes of [{run_id:'x'},{branch_id:'x'},{saved_head_revision_id:'old'},{occurrence_id:'wrong'},
      {profile_fingerprint:'f'.repeat(64)},{source_qualification_projection:null},{source_main_projection:null},
      {qualification_dates_verified:false},{actual_match_count:14},{run_mutated:true},{sporting_execution_ready:true},
      {requires_explicit_source_chronology_review:false},{schedule_fingerprint:'0'.repeat(64)}])
      await expect(verify(await scheduleReceipt(catalog,request,changes))).rejects.toThrow()
  })
})
