// @vitest-environment node
import { afterEach, describe, expect, it, vi } from 'vitest'
import { compareW52Reference, readPrivateSlamWindows, summarizeWindows } from './atpEarthW52Reference'
import { getSavedATPW52Reference } from './client'

const target={runId:'R',branchId:'B',revisionId:'H'}

// Generated lookalikes exercise the wire checks without embedding historical records.
function syntheticReport(){
  const events=Array.from({length:130},(_,i)=>{
    const season_index=i%2,calendar_year=2000+season_index
    const source_series_id='fixture_'+i
    return {source_identity:'atp_'+calendar_year+'_'+source_series_id,source_series_id,
      atp_season_year:calendar_year,
      run_weeks:[{season_week:3,year_week:3,season_index,calendar_year}]}
  })
  return {
    schema_version:'atp_earth_run_week_preview.v1',run_id:'R',branch_id:'B',saved_head_revision_id:'H',
    saved_run_calendar_verified:true,saved_package_source_verified:true,
    uses_saved_run_package_snapshot:true,uses_current_server_reference_not_run_snapshot:false,
    run_mutated:false,working_draft_mutated:false,historical_revision_mutated:false,
    no_sporting_install:true,source_reference_only:true,no_simulation_slot_or_match_generation:true,
    selected_atp_years:[2000,2001],outside_horizon:[],events,
    source_tour_bindings:{verified_occurrences:2407,selected_occurrences:Object.fromEntries(
      events.map(e=>[e.source_identity,{category_id:'fixture',series_id:e.source_series_id}]))},
    calendar:{schema_version:'run_calendar.v1',weeks_per_year:52,season_start_year_week:1,start_year:2000,season_count:3},
    w52_reference:{
      schema_version:'atp_w52_reference.v1',
      atp_windows_sha256:'90859cdcea768120cc2eb3f0994ffc2b2d22b704f4554e45c884cbf6b9965e64',
      setup_fingerprint:'05f76b81ba739669adb44a4ef0916bd85938e2497ebd3a7a8f165e35ba7b97e6',
      saved_calendar_package_fingerprint:'fe56af88fc4481678fe883c0ab4e7fa876a3ab28ae0507b1e28014cc221ac112',
      saved_source_state_fingerprint:'a'.repeat(64),atp_profiles_in_scope:0,historical_edition_credit:0,
      rights_verified:false,sporting_approval_verified:false,
    }
  }
}

afterEach(()=>vi.unstubAllGlobals())

describe('Two-year reference check',()=>{
  it('issues one Saved read with the exact selected head and no upload',async()=>{
    const server=vi.fn(async(_url:string,_init?:RequestInit)=>new Response('{}'))
    vi.stubGlobal('fetch',server)
    await getSavedATPW52Reference('R','B','H+1 &2')
    expect(server).toHaveBeenCalledTimes(1)
    const [url,init]=server.mock.calls[0]
    const request=new URL(url)
    expect(request.pathname).toBe('/admin/runs/R/branches/B/packages/saved-source-atp-reference-calendar/run-week-preview')
    expect(init?.method??'GET').toBe('GET')
    expect(init?.body).toBeUndefined()
    expect([...request.searchParams]).toEqual([
      ['validate_tour_bindings','true'],['report_outside_horizon','true'],['w52_reference_head','H+1 &2'],
      ['year','2000'],['year','2001'],
    ])
  })
  it('rejects short, excessive and same-size changed private files before parsing',async()=>{
    for(const n of [0,1404,1406])
      await expect(readPrivateSlamWindows(new Blob([new Uint8Array(n)]))).rejects.toThrow('size')
    await expect(readPrivateSlamWindows(new Blob([new Uint8Array(1405)]))).rejects.toThrow('Grand Slam projection')
  })
  it('counts shared weeks once, includes all Main weeks and sorts majors by first week',()=>{
    const event=(id:string,weeks:number[],category='ordinary',year=2000)=>({id,weeks,category,year})
    const rows=[event('A',[20,21],'grand_slam'),event('B',[2,3],'grand_slam'),event('C',[3]),
      event('D',[2,3]),event('E',[52],'ordinary',2001)]
    expect(summarizeWindows(rows)).toEqual([
      {year:2000,atp:2,majors:[rows[1],rows[0]],occupied:4,parallel:2,peak:3},
      {year:2001,atp:1,majors:[],occupied:1,parallel:0,peak:1},
    ])
  })
  it('does not trust server counts and stamps if the projected events differ',async()=>{
    await expect(compareW52Reference(syntheticReport(),target,[])).rejects.toThrow('Saved ATP windows changed')
  })
  it.each([
    ['run_id','other'],['branch_id','other'],['saved_head_revision_id','other'],
    ['uses_current_server_reference_not_run_snapshot',true],['uses_saved_run_package_snapshot',false],
    ['saved_run_calendar_verified',false],['saved_package_source_verified',false],
    ['no_sporting_install',false],['no_simulation_slot_or_match_generation',false],['source_reference_only',false],
    ['run_mutated',true],['working_draft_mutated',true],['historical_revision_mutated',true],
    ['selected_atp_years',[2000]],['outside_horizon',[{}]],['events',[]],
  ])('refuses the wrong Saved scope %s',async(key,value)=>{
    await expect(compareW52Reference({...syntheticReport(),[key]:value},target,[])).rejects.toThrow('Saved scope')
  })
  it.each([
    ['season_count',2],['season_start_year_week',2],['start_year',1999],['weeks_per_year',53],
  ])('refuses a mismatch in calendar %s',async(key,value)=>{
    const r=syntheticReport()
    Object.assign(r.calendar,{[key]:value})
    await expect(compareW52Reference(r,target,[])).rejects.toThrow('W52 source')
  })
  it.each([
    ['setup_fingerprint','0'.repeat(64)],['atp_windows_sha256','1'.repeat(64)],
    ['saved_source_state_fingerprint',''],['saved_calendar_package_fingerprint','2'.repeat(64)],
    ['atp_profiles_in_scope',1],['rights_verified',true],['sporting_approval_verified',true],
    ['historical_edition_credit',1],
  ])('rejects an incorrect claim or version in %s',async(key,value)=>{
    const r=syntheticReport()
    Object.assign(r.w52_reference,{[key]:value})
    await expect(compareW52Reference(r,target,[])).rejects.toThrow('W52 source')
  })
  it('requires bound identities, exact years and Week alignment',async()=>{
    const r=syntheticReport()
    const last=r.events[r.events.length-1]
    last.run_weeks[0].season_index=0
    await expect(compareW52Reference(r,target,[])).rejects.toThrow('Run week')
    last.source_series_id='different'
    await expect(compareW52Reference(r,target,[])).rejects.toThrow('Tour binding')
  })
})
