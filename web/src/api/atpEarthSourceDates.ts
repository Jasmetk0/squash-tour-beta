import {atpScheduleDigest,isATPRecord} from './atpKnockoutSchedule'
import type {SourceWindow} from './atpEarthW52Reference'

// Hash the exact source dates, independently of the projected weeks.
// The private preflight checks these against the pinned source bytes.
export const ATP_DATES='0b02c6cfd1dbb2c93c7c2bb10757b539c510751b1d2d1f3517cc336d8b63ef90'
export const SLAM_DATES='90f5f431877dfec50ea47003df27785b46cbd9bd35ff7bec6191ad7f122127a8'
type Interval=SourceWindow & {start:string;end:string;flags:string[]}
type Difference={first:Interval;second:Interval;original?:{start:string;end:string};commonWeeks:number[]}

const day=86400000
const invalid=()=>new Error('Original ATP or Grand Slam Main dates differ from the pinned source intervals')
const byId=(a:{id:string},b:{id:string})=>a.id<b.id?-1:a.id>b.id?1:0

// Each of the eight checked Main windows occupies two full ISO weeks.
// No dates derived here can be displayed unless the complete ordered
// list matches the original Main date digest. This does not apply to Q.
export async function checkedMainDates(majors:SourceWindow[]):Promise<Interval[]>{
  const dates=majors.map(({id,weeks,year})=>{
    if (weeks.length!==2 || weeks[1]!==weeks[0]+1) throw invalid()
    const jan4=Date.UTC(year,0,4)
    const monday=jan4-((new Date(jan4).getUTCDay()+6)%7)*day+7*(weeks[0]-1)*day
    return {id,start:new Date(monday).toISOString().slice(0,10),end:new Date(monday+13*day).toISOString().slice(0,10)}
  })
  if (await atpScheduleDigest([...dates].sort(byId))!==SLAM_DATES) throw invalid()
  return majors.map((e,i)=>({...e,...dates[i],flags:[]}))
}

export async function checkedATPDates(saved:unknown,rows:SourceWindow[]):Promise<Interval[]>{
  if (!isATPRecord(saved) || !Array.isArray(saved.events) || saved.events.length!==rows.length) throw invalid()
  const dates=saved.events.map((event:unknown,i:number)=>{
    if (!isATPRecord(event) || event.source_identity!==rows[i].id ||
        typeof event.source_start_date!=='string' || typeof event.source_end_date!=='string' ||
        !Array.isArray(event.review_flags) || !event.review_flags.every(f=>typeof f==='string')) throw invalid()
    return {id:rows[i].id,start:event.source_start_date,end:event.source_end_date,flags:event.review_flags as string[]}
  })
  if (await atpScheduleDigest([...dates].sort(byId))!==ATP_DATES) throw invalid()
  return rows.map((r,i)=>({...r,...dates[i]}))
}

export function changedOverlaps(rows:Interval[]):Difference[]{
  const differences:Difference[]=[]
  for(const [i,first] of rows.entries())for(const second of rows.slice(i+1)){
    if (first.year!==second.year) continue
    const start=first.start>second.start?first.start:second.start
    const end=first.end<second.end?first.end:second.end
    const commonWeeks=first.weeks.filter(w=>second.weeks.includes(w))
    if ((start<=end)!==(commonWeeks.length>0)) differences.push({
      first,second,commonWeeks,...(start<=end?{original:{start,end}}:{}),
    })
  }
  return differences
}
