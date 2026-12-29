/** Validate a Saved ATP round proposal without creating a tournament or awarding points. */
import type {ATPSourcedEditionCatalog, ATPWindow, SavedATPEntry} from './atpSourcedEditions'
import type {TourWeek} from './calendarTour'

type Clock=TourWeek['calendar']
type Round={week:TourWeek;slot:number}
type Award={stage:string;points:number}
export type KnockoutCheck={
  id:string;profile:string;qualification:TourWeek;main:TourWeek;matches:number;table:string
  qAwards:Award[];mainAwards:Award[]
  rounds:{qualification:number[];main:number[]};byes:number
  qualificationByes:number[]
}
export type ScheduleRequest={
  expected_saved_head:string;expected_profile_fingerprint:string
  schedule:{schema_version:'knockout_run_round_schedule.v1';calendar:Clock;qualification:Round[];main:Round[]}
}
export type ReviewIssue='dates'|'outside'|'split'|'clock'|'awards'|'shape'
const invalid=()=>new Error('The ATP proposal does not match the Saved source')
const integer=(n:unknown,min:number):n is number=>typeof n==='number'&&Number.isSafeInteger(n)&&n>=min
const record=(o:unknown):o is Record<string,unknown>=>!!o&&typeof o==='object'&&!Array.isArray(o)
const digest=(o:unknown):o is string=>typeof o==='string'&&/^[a-f0-9]{64}$/.test(o)

// The compared ATP objects use ASCII field names, strings and integer values.
function canonical(value:unknown):string {
  return JSON.stringify(value,(_,v:unknown)=>record(v)
    ?Object.fromEntries(Object.keys(v).sort().map(key=>[key,v[key]])):v)
}
const equal=(a:unknown,b:unknown)=>canonical(a)===canonical(b)
export {record as isATPRecord,digest as isATPDigest,equal as sameATPValue}
export async function atpScheduleDigest(value:unknown):Promise<string>{
  const bytes=new TextEncoder().encode(canonical(value))
  const raw=await crypto.subtle.digest('SHA-256',bytes)
  return Array.from(new Uint8Array(raw),v=>v.toString(16).padStart(2,'0')).join('')
}

function position(calendar:Clock,window:ATPWindow,qualification:boolean):TourWeek|null {
  if(window.run_ordinals?.length!==1||window.run_weeks?.length!==1||window.outside_year_weeks?.length)return null
  const p=window.run_weeks[0],s=p.season_index,w=p.season_week
  if(!integer(s,0)||s>=calendar.season_count||!integer(w,1)||w>52||window.run_ordinals[0]!==52*s+w-1)return null
  const yearWeek=qualification?window.iso_year_weeks?.[0]:p
  const absolute=calendar.season_start_year_week+w-2
  if(!yearWeek||yearWeek.year_week!==absolute%52+1||
    yearWeek.calendar_year!==calendar.start_year+s+Math.floor(absolute/52))return null
  return {calendar,season_index:s,week:w}
}

function awards(values:unknown,source:unknown,rounds:number):Award[] {
  if(!record(source)||!Array.isArray(values)||values.length!==rounds+1||Object.keys(source).length!==values.length)throw invalid()
  const seen=new Set<string>()
  return values.map(row=>{
    if(!record(row)||typeof row.stage!=='string'||seen.has(row.stage)||!integer(row.points,0)||source[row.stage]!==row.points)throw invalid()
    seen.add(row.stage)
    return {stage:row.stage,points:row.points}
  })
}

function sameDistribution(rows:unknown,main:Award[],q:Award[]){
  if(!Array.isArray(rows))return false
  const expected=new Map(main.map(row=>[row.stage,row.points]))
  const labels=['qualification_winner','qualification_final','qualification_semifinal']
  for(const [index,row] of q.entries()){
    const stage=labels[index]??'qualification_round'
    if(expected.has(stage)&&expected.get(stage)!==row.points)return false
    expected.set(stage,row.points)
  }
  if(rows.length!==expected.size)return false
  return rows.every(row=>record(row)&&typeof row.stage==='string'&&expected.has(row.stage)&&
    expected.get(row.stage)===row.points&&expected.delete(row.stage))
}

/** Only verified single-week projections for both phases are offered here.
 * More than one source week needs separate week choices per round. */
export async function reviewKnockout(
  calendar:Clock|undefined, entry:SavedATPEntry,
):Promise<KnockoutCheck|ReviewIssue>{
  const {profile:p,profile_fingerprint:id,knockout_geometry:g,knockout_award_review:review,
    calendar_projection:m,qualification_calendar_projection:q}=entry
  if(!calendar||calendar.schema_version!=='run_calendar.v1'||calendar.weeks_per_year!==52||
    !integer(calendar.start_year,0)||!integer(calendar.season_count,1)||
    !integer(calendar.season_start_year_week,1)||calendar.season_start_year_week>52)return 'clock'
  if(p.schema_version!=='atp_squash_knockout_profile.v2'||p.qualification_date_status!=='verified'||
    !p.qualification_date_evidence||!q||q.schema_version!=='atp_qualification_week_projection.v1'||
    q.sporting_execution_ready!==false||q.source_start_date!==p.qualification_date_evidence.start_date||
    q.source_end_date!==p.qualification_date_evidence.end_date||!equal(q.source_urls,p.qualification_date_evidence.source_urls)||
    !equal(q.source_published_dates,p.qualification_date_evidence.published_dates)||
    m.source_identity!==p.occurrence_id||m.source_start_date!==p.source_start_date||m.source_end_date!==p.source_end_date)return 'dates'
  if(q.outside_year_weeks?.length||m.outside_year_weeks?.length||!q.run_ordinals||!m.run_ordinals)return 'outside'
  if(m.source_finish_after_mapped_occupancy!==false||q.iso_year_weeks?.length!==1||
    q.run_ordinals.length!==1||m.run_ordinals.length!==1)return 'dates'
  const qualification=position(calendar,q,true),main=position(calendar,m,false)
  if(!qualification||!main)return 'clock'
  if(qualification.season_index!==main.season_index)return 'split'
  if(qualification.week>main.week)return 'dates'
  if(!digest(id)||entry.execution_supported!==false||p.ranked!==true||!record(g)||g.schema_version!=='atp_knockout_geometry.v1'||
    !record(g.main)||g.sporting_execution_ready!==false||!Array.isArray(g.qualification_sections)||
    !integer(p.qualifier_spots,1)||!integer(p.main_entrants,2)||!integer(p.qualification_entrants,2)||
    !integer(p.byes,0)||!integer(p.wild_cards,0)||!integer(p.seeds_count,0)||p.seeds_count>p.main_entrants||
    g.main.source_main_entrants!==p.main_entrants||g.main.wild_card_slots!==p.wild_cards||g.main.unplaced_byes!==p.byes||
    g.main.bracket_capacity!==p.main_entrants+p.byes||p.byes>=p.main_entrants||g.qualification_sections.length!==p.qualifier_spots||
    !integer(g.main.direct_main_slots,0)||g.main.direct_main_slots+p.wild_cards+p.qualifier_spots!==p.main_entrants||
    g.actual_match_count!==p.main_entrants-1+p.qualification_entrants-p.qualifier_spots||
    await atpScheduleDigest(p)!==g.profile_fingerprint)return 'shape'
  const sections=g.qualification_sections,cap=sections[0]?.bracket_capacity
  if(!integer(cap,2)||cap>128||!Number.isInteger(Math.log2(cap))||
    !Number.isInteger(Math.log2(g.main.bracket_capacity))||g.main.bracket_capacity>128||
    !sections.every((section,i)=>record(section)&&section.bracket_capacity===cap&&
      section.section_id==='Q'+(i+1)&&section.qualifier_placeholder_id===section.section_id&&
      integer(section.source_entrant_count,2)&&integer(section.unplaced_byes,0)&&
      section.source_entrant_count+section.unplaced_byes===cap&&section.source_entrant_count>section.unplaced_byes)||
    sections.reduce((n,section)=>n+section.source_entrant_count,0)!==p.qualification_entrants)return 'shape'
  if(!record(review)||review.schema_version!=='atp_saved_knockout_award_review.v1'||
    review.format_scope!=='saved_atp_geometry_only'||review.profile_fingerprint!==id||
    review.comparison!=='exact'||!equal(review.blockers,[])||review.run_mutated!==false||
    review.sporting_execution_ready!==false||!record(review.projection))return 'awards'
  const {review_fingerprint,...body}=review
  const projection=review.projection, ref=projection.edition, table=projection.template
  if(!record(ref)||!record(table)||review_fingerprint!==await atpScheduleDigest(body)||
    review.projection_fingerprint!==await atpScheduleDigest(projection)||
    projection.schema_version!=='knockout_award_projection.v1'||projection.sporting_execution_ready!==false||
    !equal(projection.blockers,[])||!Array.isArray(projection.canonical_point_distribution)||
    !equal(projection.qualification_physical_capacities,sections.map(s=>s.bracket_capacity))||
    ref.edition_id!==p.occurrence_id||ref.format_fingerprint!==await atpScheduleDigest(g)||
    table.schema_version!=='knockout_award_template.v1'||table.award_rule!=='fixed-stage.v1'||
    table.ranking_status!=='ranked'||table.main_physical_capacity!==g.main.bracket_capacity||
    table.qualification_section_physical_capacity!==cap||table.revision!==1||ref.award_template_revision!==table.revision||
    typeof table.template_id!=='string'||ref.award_template_id!==table.template_id||
    !digest(ref.award_template_fingerprint)||ref.award_template_fingerprint!==await atpScheduleDigest(table))return 'awards'
  const qAwards=awards(table.qualification_awards,p.qualification_points,Math.log2(cap))
  const mainAwards=awards(table.main_awards,p.main_points,Math.log2(g.main.bracket_capacity))
  const stages=['champion','finalist','semifinal','quarterfinal','round_of_16','round_of_32','round_of_64','round_of_128']
  if(!sameDistribution(projection.canonical_point_distribution,mainAwards,qAwards)||
    qAwards[0].stage!=='qualifier'||mainAwards.some((row,i)=>row.stage!==stages[i])||
    qAwards.slice(1).some((row,i)=>row.points>=qAwards[0].points||row.stage!=='round_'+(qAwards.length-i-1)+'_loss'))return 'awards'
  const qByes=sections.length*cap-p.qualification_entrants
  const counts=(size:number,byes:number,brackets=1)=>Array.from({length:Math.log2(size)},
    (_,i)=>brackets*size/(2**(i+1))-(i===0?byes:0))
  const rounds={qualification:counts(cap,qByes,sections.length),main:counts(g.main.bracket_capacity,p.byes)}
  return {id:p.occurrence_id,profile:id,qualification,main,matches:g.actual_match_count,mainAwards,qAwards,
    rounds,byes:p.byes+qByes,qualificationByes:sections.map(s=>s.unplaced_byes),table:ref.award_template_fingerprint}
}

export function proposeSchedule(
  catalog:ATPSourcedEditionCatalog,entry:SavedATPEntry,check:KnockoutCheck,values:string[],
):ScheduleRequest|null {
  const count=check.qAwards.length-1
  if(!catalog.entries.includes(entry)||entry.profile.occurrence_id!==check.id||entry.profile_fingerprint!==check.profile||
    !equal(catalog.run_calendar,check.main.calendar)||!equal(catalog.run_calendar,check.qualification.calendar)||
    values.length!==count+check.mainAwards.length-1||
    !values.every(v=>typeof v==='string'&&/^[1-9][0-9]*$/.test(v)&&Number.isSafeInteger(Number(v))))return null
  const slots=values.map((v,i)=>({week:i<count?check.qualification:check.main,slot:Number(v)}))
  if(slots.some((s,i)=>i>0&&s.week.week===slots[i-1].week.week&&s.slot<=slots[i-1].slot))return null
  return {
    expected_saved_head:catalog.saved_head_revision_id,expected_profile_fingerprint:entry.profile_fingerprint,
    schedule:{schema_version:'knockout_run_round_schedule.v1',calendar:check.main.calendar,
      qualification:slots.slice(0,count),main:slots.slice(count)},
  }
}

export async function verifyScheduleReceipt(
  value:unknown,catalog:ATPSourcedEditionCatalog,entry:SavedATPEntry,request:ScheduleRequest,check:KnockoutCheck,
):Promise<string>{
  if(request.expected_saved_head!==catalog.saved_head_revision_id||request.expected_profile_fingerprint!==entry.profile_fingerprint||
    check.id!==entry.profile.occurrence_id||check.profile!==entry.profile_fingerprint||
    !record(value)||value.schema_version!=='atp_knockout_schedule_preview.v1'||
    value.run_id!==catalog.run_id||value.branch_id!==catalog.branch_id||value.saved_head_revision_id!==catalog.saved_head_revision_id||
    value.occurrence_id!==entry.profile.occurrence_id||value.profile_fingerprint!==entry.profile_fingerprint||
    value.run_mutated!==false||value.sporting_execution_ready!==false||value.requires_explicit_source_chronology_review!==true||
    value.qualification_dates_verified!==true||value.actual_match_count!==check.matches||
    !equal(value.source_main_projection,entry.calendar_projection)||
    !equal(value.source_qualification_projection,entry.qualification_calendar_projection)||
    !equal(value.schedule,request.schedule)||value.schedule_fingerprint!==await atpScheduleDigest(request.schedule))throw invalid()
  const {preview_fingerprint,...body}=value
  if(!digest(preview_fingerprint)||preview_fingerprint!==await atpScheduleDigest(body))throw invalid()
  return preview_fingerprint
}
