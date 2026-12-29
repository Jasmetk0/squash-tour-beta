import {record, type ImportedW52, type TourProfile} from './gen2Managed'
import {denseATPId, denseATPSource, readDenseATP} from './gen2ATPDense'
import type {PendingPortfolioEntry, PortfolioRead} from './gen2ManagedTour'

// Only exact synthetic test portfolios can reuse these Admin controls.
// The server verifies the original generation, package, graph and Saved root.
const small = ['synthetic-template-open','synthetic-finals']
const large = [0,1].flatMap(s=>[
  s===0?'synthetic-centre':'synthetic-open-1-0',
  ...[1,2,3].map(n=>'synthetic-open-'+s+'-'+n), 'synthetic-finals-'+s,
])
const starts = [9,20,33,45]
const fixtures = [
  {id:'synthetic-w52-atp-prestart-finals-v1',order:small,adopt:true,
    source:'97a6935a54173c24447aad5a572643f8fb321c0a05cd372850d6a65b73dd0e2b'},
  {id:'synthetic-w52-atp-live-finals-v1',order:small,adopt:false,
    source:'1929f8e301e376a83069795c1c49017ad9dfe177c829bc45b763730d5120568f'},
  {id:'synthetic-w52-atp-two-seasons-finals-v1',order:large,adopt:true,
    source:'2c1bee6f810d7ab715e5ca592377ef0fa4a9db1f78bdbac253da952cdfd71763'},
]

type Week = {calendar:unknown;season_index:number;week:number}
type Review = {status:ImportedW52;profile?:TourProfile}

export function readATPTemplate(
  value:unknown, week:Week, installed:string[], portfolio?:PortfolioRead, pending?:PendingPortfolioEntry,
  saved=true,
):Review {
  const invalid=()=>new Error('Imported ATP template differs from its verified W52 portfolio')
  if (!record(value) || value.schema_version!=='managed_w52_template_binding.v1' ||
      (value.status!=='ready' && value.status!=='saved_ancestry_required' && value.status!=='unreviewed_generation')) throw invalid()
  const dense=value.profile_id===denseATPId && value.source_fingerprint===denseATPSource
  const fixture=fixtures.find(f=>f.id===value.profile_id && f.source===value.source_fingerprint)
  const {calendar:c,season_index:s,week:w}=week
  if (!portfolio || !record(c) || c.schema_version!=='run_calendar.v1' || c.start_year!==2030 ||
      c.weeks_per_year!==52 || c.season_start_year_week!==1 || typeof c.season_count!=='number' ||
      c.season_count!==(dense || fixture?.order===large?3:2) ||
      !Number.isSafeInteger(w) || w<1 || w>52 || !Number.isSafeInteger(s) || s<0 || s>=c.season_count) throw invalid()
  if (dense) return readDenseATP(value.status,52*s+w-1,installed,portfolio,pending,saved)
  if (!fixture) throw invalid()
  const {order,id}=fixture
  const finals=order.filter(key=>key.startsWith('synthetic-finals'))
  const members=portfolio.editions.map(e=>e.edition_id)
  if (new Set(installed).size!==installed.length || installed.some(key=>!order.includes(key)) ||
      new Set(members).size!==members.length ||
      members.some(key=>!order.includes(key) || finals.includes(key))) throw invalid()
  const data=pending?.data
  const first=s===0 && w===1
  // The pending command can still refer to the last Saved receipts after
  // Execute. Only an unsaved view may also show its exact resulting roster.
  const exact=(keys:string[])=>installed.length===keys.length && installed.every((key,i)=>key===keys[i])
  const scheduled=order.slice(1)
  if (data && data.schema_version!=='native_entry_portfolio_slot.v1') throw invalid()
  // The Saved list retains an insufficient-applications outcome through the
  // Main week. Its live Draw removes just that Edition from the Schedule.
  const removed=new Set<string>()
  if (value.status==='ready') {
    const last=order===large ? [2,21,34,46,48,62,73,86,98,100] : [fixture.adopt?2:3,11]
    const now=52*s+w
    for (const {edition_id:key,outcome} of portfolio.editions) {
      if (outcome!=='insufficient_applications') continue
      const i=order.indexOf(key)
      const justClosed=!saved && !data && now===last[i]+1
      if ((fixture.adopt && i===0) || installed.includes(key) || now<last[i]-2 ||
          (now>last[i] && !justClosed) || data?.stage==='schedule') throw invalid()
      removed.add(key)
    }
    // Execute may have removed the event before its outcome becomes Saved.
    // The pending Draw's own identity and date are checked below.
    const draftDraw=!saved && data?.stage==='draw' && data.edition_id
    if (draftDraw && portfolio.editions.find(row=>row.edition_id===draftDraw)?.outcome===null) removed.add(draftDraw)
    if (!first || !data) {
      if (order.some((key,i)=>last[i]>=now && !installed.includes(key) && !removed.has(key)) ||
          !exact(order.filter(key=>installed.includes(key)))) throw invalid()
    }
  }
  if (data?.stage==='schedule' && (!first || portfolio.editions.some(row=>row.outcome!==null) ||
      !(exact([]) || (!saved && exact(scheduled))))) throw invalid()
  // Both the pending command and the public outcome are read from the
  // previous Saved receipts, including while its Execute is still a Draft.
  if ((data?.stage==='draw' || data?.stage==='adopt-draw') &&
      portfolio.editions.find(row=>row.edition_id===data.edition_id)?.outcome!==null) throw invalid()
  if (data?.stage==='adopt-draw' || (data?.stage==='draw' && first)) {
    if (!first || data.edition_id!==order[0] || fixture.adopt!==(data.stage==='adopt-draw') ||
        !members.includes(order[0]) || !(exact(scheduled) || (!saved && exact(order)))) throw invalid()
  } else if (data?.stage==='draw') {
    const index=starts.indexOf(w+1)
    if (order!==large || s>1 || index<0 || (s===0 && index===0) ||
        !data.edition_id || data.edition_id!==order[s*5+index] ||
        !members.includes(data.edition_id) || !(installed.includes(data.edition_id) || removed.has(data.edition_id))) throw invalid()
  }
  if (data?.stage.startsWith('finals-') &&
      (w!==(order===large?48:11) || s>=finals.length || !installed.includes(finals[s]))) throw invalid()
  if (data?.stage==='decide') {
    const index=starts.findIndex((q,i)=>(s===1 || i!==0) && w>=q-5 && w<=q-3)
    if (order!==large || s>1 || data.ordinal>2 || index<0 || !installed.includes(order[s*5+index])) throw invalid()
    if (saved) {
      const {slot}=portfolio,now=52*s+w-1
      if (portfolio.editions.find(row=>row.edition_id===order[s*5+index])?.outcome!==null ||
          (data.ordinal===2 ? slot?.[0]!==now || slot[1]!==1 : slot && slot[0]>=now)) throw invalid()
    }
  }
  if (value.status!=='ready') return {status:value.status}
  const editions=order.map((edition_id,i)=>({
    edition_id,label:order===small ? (i===0?'S1 · M28 / Q16':'S1 · Finals')
      : 'S'+(1+Math.floor(i/5))+' · '+(i%5===4?'Finals':'Open '+(i%5+1)+' · M128 / Q128'),
  }))
  return {status:value.status,profile:{
    id,kind:'tour',label:order===small?'W52 · M28 / Q16 + Finals':'W52 · 8 × M128 / Q128 + 2 × Finals',
    edition_id:order[0],entry_count:0,adoption_schema:'native_entry_portfolio_slot.v1',
    auto_entry:true,entryPortfolio:editions,
  }}
}
