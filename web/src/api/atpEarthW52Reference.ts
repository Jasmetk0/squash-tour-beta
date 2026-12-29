/** Compare only the two pinned source projections. No sporting rule or approval is inferred. */
import {changedOverlaps,checkedATPDates,checkedMainDates} from './atpEarthSourceDates'

const SETUP='05f76b81ba739669adb44a4ef0916bd85938e2497ebd3a7a8f165e35ba7b97e6'
const CALENDAR='fe56af88fc4481678fe883c0ab4e7fa876a3ab28ae0507b1e28014cc221ac112'
const ATP_WINDOWS='90859cdcea768120cc2eb3f0994ffc2b2d22b704f4554e45c884cbf6b9965e64'
const SLAM_SOURCE='712c161ef34c335c4a2b58fafed2491b2e24ba7042610305f689c6efa25a2707'
export const SLAM_WINDOWS='1cef3fdd1915ecbae71618fcd44b46255a2db8bfa90b691ee99252953518b982'
export const ALL_WINDOWS='c8f300aa43ba28c52d9b9f0532d3aab60339b55b54cdf19a598aede4b1149526'

export type SourceWindow={category:string;id:string;weeks:number[];year:number}
export type ComparisonTarget={runId:string;branchId:string;revisionId:string}

function record(v:unknown):v is Record<string,unknown>{
  return !!v&&typeof v==='object'&&!Array.isArray(v)
}
function year(v:unknown):v is 2000|2001 {return v===2000||v===2001}
function week(v:unknown):v is number {return typeof v==='number'&&Number.isInteger(v)&&v>=1&&v<=52}
async function digest(bytes:ArrayBuffer):Promise<string>{
  const raw=await crypto.subtle.digest('SHA-256',bytes)
  return Array.from(new Uint8Array(raw),v=>v.toString(16).padStart(2,'0')).join('')
}
function projectionDigest(rows:SourceWindow[]):Promise<string>{
  // Match Python canonical_bytes for this projection of ASCII identifiers and integers.
  const sorted=[...rows].sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0)
  const canonical=sorted.map(({category,id,weeks,year})=>({category,id,weeks,year}))
  return digest(new TextEncoder().encode(JSON.stringify(canonical)).buffer)
}

export async function readPrivateSlamWindows(file:Blob):Promise<SourceWindow[]> {
  if(file.size!==1405)throw new Error('Unexpected W52 projection size')
  const bytes=await file.arrayBuffer()
  if(await digest(bytes)!==SLAM_WINDOWS)throw new Error('Unexpected Grand Slam projection')
  const rows:unknown=JSON.parse(new TextDecoder().decode(bytes))
  if(!Array.isArray(rows)||rows.length!==8)throw new Error('Incomplete Grand Slam projection')
  return rows.map((row:unknown)=>{
    if(!record(row)||!year(row.year)||row.source_sha256!==SLAM_SOURCE||row.category!=='grand_slam'||
       typeof row.id!=='string'||!Array.isArray(row.weeks)||row.weeks.length!==2||
       !row.weeks.every(week)||row.weeks[1]!==row.weeks[0]+1)throw new Error('Invalid Grand Slam window')
    return {category:row.category,id:row.id,weeks:row.weeks,year:row.year}
  })
}

function savedRows(value:unknown,target:ComparisonTarget):SourceWindow[]{
  if(!record(value)||value.schema_version!=='atp_earth_run_week_preview.v1'||
     value.run_id!==target.runId||value.branch_id!==target.branchId||value.saved_head_revision_id!==target.revisionId||
     value.saved_run_calendar_verified!==true||value.saved_package_source_verified!==true||
     value.uses_saved_run_package_snapshot!==true||value.uses_current_server_reference_not_run_snapshot!==false||
     value.run_mutated!==false||value.working_draft_mutated!==false||value.historical_revision_mutated!==false||
     value.no_sporting_install!==true||value.source_reference_only!==true||
     value.no_simulation_slot_or_match_generation!==true||!record(value.calendar)||
     !record(value.w52_reference)||!record(value.source_tour_bindings)||
     value.source_tour_bindings.verified_occurrences!==2407||
     !record(value.source_tour_bindings.selected_occurrences)||!Array.isArray(value.events)||
     value.events.length!==130||!Array.isArray(value.outside_horizon)||value.outside_horizon.length!==0||
     JSON.stringify(value.selected_atp_years)!=='[2000,2001]')throw new Error('Incorrect Saved scope')
  const c=value.calendar,ref=value.w52_reference,bindings=value.source_tour_bindings.selected_occurrences
  if(c.schema_version!=='run_calendar.v1'||c.weeks_per_year!==52||c.season_start_year_week!==1||
     c.start_year!==2000||typeof c.season_count!=='number'||!Number.isSafeInteger(c.season_count)||c.season_count<3||
     ref.schema_version!=='atp_w52_reference.v1'||ref.atp_windows_sha256!==ATP_WINDOWS||
     ref.setup_fingerprint!==SETUP||ref.saved_calendar_package_fingerprint!==CALENDAR||
     ref.atp_profiles_in_scope!==0||ref.historical_edition_credit!==0||
     ref.rights_verified!==false||ref.sporting_approval_verified!==false||
     typeof ref.saved_source_state_fingerprint!=='string'||!/^[0-9a-f]{64}$/.test(ref.saved_source_state_fingerprint)||
     Object.keys(bindings).length!==130)throw new Error('Incorrect W52 source')
  return value.events.map((event:unknown)=>{
    if(!record(event)||!year(event.atp_season_year)||typeof event.source_identity!=='string'||
       !Array.isArray(event.run_weeks))throw new Error('Invalid source row')
    const id=event.source_identity,archiveYear=event.atp_season_year,binding=bindings[id]
    if(!record(binding)||typeof binding.category_id!=='string'||typeof binding.series_id!=='string'||
       binding.series_id!==event.source_series_id||id!=='atp_'+archiveYear+'_'+binding.series_id)
      throw new Error('Invalid Tour binding')
    const weeks=event.run_weeks.map((position:unknown)=>{
      if(!record(position)||!week(position.season_week)||position.year_week!==position.season_week||
         position.calendar_year!==archiveYear||position.season_index!==archiveYear-2000)
        throw new Error('Incorrect Run week')
      return position.season_week
    })
    return {category:binding.category_id,id,weeks,year:archiveYear}
  })
}

export function summarizeWindows(rows:SourceWindow[]){
  return [2000,2001].map(y=>{
    const events=rows.filter(row=>row.year===y)
    const majors=events.filter(row=>row.category==='grand_slam').sort((a,b)=>a.weeks[0]-b.weeks[0])
    const counts=Array<number>(52).fill(0)
    for(const row of events)for(const w of row.weeks)counts[w-1]++
    return {year:y,atp:events.length-majors.length,majors,occupied:counts.filter(n=>n>0).length,
      parallel:counts.filter(n=>n>1).length,peak:Math.max(...counts)}
  })
}

export async function compareW52Reference(saved:unknown,target:ComparisonTarget,majors:SourceWindow[]){
  const rows=savedRows(saved,target)
  if(await projectionDigest(rows)!==ATP_WINDOWS)throw new Error('Saved ATP windows changed')
  const combined=[...rows,...majors]
  if(await projectionDigest(combined)!==ALL_WINDOWS)throw new Error('Combined W52 windows changed')
  const intervals=[...await checkedATPDates(saved,rows),...await checkedMainDates(majors)]
  const changes=changedOverlaps(intervals)
  return summarizeWindows(combined).map(row=>({...row,changes:changes.filter(d=>d.first.year===row.year)}))
}
