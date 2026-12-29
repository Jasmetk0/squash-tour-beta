import {record} from './gen2Managed'
import type {TourView, TourWeek} from './calendarTour'
import type {PortfolioStage} from './gen2ManagedTour'

export type ATPAdmission = {
  editionId:string;season:number;week:number;drawn:boolean
  seats:{seed:number;playerId:string;points:number;rank:number;direct?:string}[]
}

const invalid=()=>new Error('Saved ATP Finals do not match the reviewed field and cutoff')
const sameClock=(c:unknown,expected:TourWeek['calendar'])=>record(c) &&
  c.schema_version===expected.schema_version && c.start_year===expected.start_year &&
  c.weeks_per_year===expected.weeks_per_year && c.season_start_year_week===expected.season_start_year_week &&
  c.season_count===expected.season_count

// Only the public, Saved admission is evidence. Never calculate a replacement
// field from the current Official ranking or from an unsaved Draw.
function admission(row:unknown,season:number,week:number,now:TourWeek,multi:boolean):ATPAdmission {
  const editionId=multi?'synthetic-finals-'+season:'synthetic-finals'
  const feeder=multi?'synthetic-open-'+season+'-1':'synthetic-template-open'
  if (!record(row) || row.edition_id!==editionId || !record(row.cutoff_week) ||
      !sameClock(row.cutoff_week.calendar,now.calendar) || row.cutoff_week.season_index!==season ||
      row.cutoff_week.week!==week || season>now.season_index || (season===now.season_index && week>now.week) ||
      (row.draw_status!=='draw_saved' && row.draw_status!=='admission_saved') ||
      !Array.isArray(row.race) || !Array.isArray(row.participants) || row.participants.length!==8) throw invalid()
  const race=new Map<string,{rank:number;points:number}>()
  let previous=Infinity
  for (const r of row.race) {
    if (!record(r) || typeof r.player_id!=='string' || !r.player_id || race.has(r.player_id) ||
        r.rank!==race.size+1 || typeof r.race_points!=='number' || !Number.isSafeInteger(r.race_points) ||
        r.race_points<0 || r.race_points>previous) throw invalid()
    previous=r.race_points
    race.set(r.player_id,{rank:r.rank,points:r.race_points})
  }
  const selected=new Set<string>()
  const seats=row.participants.map((p,i)=>{
    if (!record(p) || p.seed!==i+1 || typeof p.player_id!=='string' || selected.has(p.player_id) ||
        !Array.isArray(p.direct_entry_event_ids)) throw invalid()
    const result=race.get(p.player_id),direct=p.qualification_source==='direct_entry'
    if (!result || p.race_rank!==result.rank || p.race_points!==result.points ||
        (direct ? p.direct_entry_event_ids.length!==1 || p.direct_entry_event_ids[0]!==feeder
          : p.qualification_source!=='race' || p.direct_entry_event_ids.length!==0)) throw invalid()
    selected.add(p.player_id)
    return {seed:i+1,playerId:p.player_id,...result,...(direct?{direct:feeder}:{})}
  })
  if (seats.filter(s=>s.direct).length>1) throw invalid()
  return {editionId,season,week,drawn:row.draw_status==='draw_saved',seats}
}

export function readATPFinals(value:unknown,now:TourWeek,stage:PortfolioStage|undefined,saved:boolean):ATPAdmission[] {
  const multi=now.calendar.season_count===3
  const week=multi?48:11
  if (!record(value) || (multi ? 'finals' in value : 'finals_reservations' in value)) throw invalid()
  const rows=multi?value.finals_reservations:('finals' in value?[value.finals]:[])
  if (!Array.isArray(rows) || rows.length>(multi?2:1)) throw invalid()
  const fields=rows.map((row,i)=>admission(row,i,week,now,multi))
  const s=now.season_index
  for (const field of fields) {
    if (!field.drawn && (field.season!==s || field.week!==now.week || stage!=='finals-draw')) throw invalid()
  }
  if (stage==='finals-admission' && fields.length!==s) throw invalid()
  if (stage==='finals-draw' && (!fields[s] || fields[s].drawn)) throw invalid()
  if (saved && !stage?.startsWith('finals-') &&
      fields.length!==Math.min(multi?2:1,s+Number(now.week>=week))) throw invalid()
  return fields
}

// A profile names all years. A playable slot must belong to a live Draw in
// this week. Past Editions can still be selected for history.
export function isATPTemplateSlot(view:TourView,fields:ATPAdmission[]):boolean {
  const slot=view.next_slot,state=view.state
  if (!slot || !state || !Array.isArray(slot.matches) || !Number.isSafeInteger(slot.number) || slot.number<1 ||
      !Number.isSafeInteger(slot.remaining) || slot.remaining<1 || slot.remaining!==slot.matches.filter(m=>m.completed===false).length ||
      new Set(slot.matches.map(m=>m.match_id)).size!==slot.matches.length) return false
  const {week:now}=state
  const sameWeek=(w:TourWeek)=>w && w.season_index===now.season_index && w.week===now.week && sameClock(w.calendar,now.calendar)
  return slot.matches.every(m=>{
    const row=state.editions.find(e=>e.edition.edition_id===m.edition_id)
    if (!row?.draw || row.result_confirmed || !m.match_id) return false
    const plan=row.canonical_binding?.schedule
    if (plan) return Boolean(row.draw.main) && [...plan.qualification,...plan.main].some(p=>
      p && typeof p!=='number' && p.slot===slot.number && sameWeek(p.week))
    const field=fields.find(f=>f.editionId===m.edition_id)
    return Boolean(field?.drawn && field.season===now.season_index && field.week===now.week &&
      sameWeek(row.edition.week) && row.draw.topology?.group_slots?.length===8)
  })
}
