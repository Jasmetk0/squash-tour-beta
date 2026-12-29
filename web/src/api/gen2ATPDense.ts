import type {ImportedW52, TourProfile} from './gen2Managed'
import type {PendingPortfolioEntry, PortfolioRead} from './gen2ManagedTour'

// This is the identity and review window of one compiled *synthetic* graph.
// The edition order and every Draw/end pair are cross-checked against the
// Python compiler. Actions always come from the server's signed portfolio.
export const denseATPId = 'synthetic-w52-atp-dense-finals-v1'
export const denseATPSource = '1ee204f9aa730a6d5f363b1848f28f60c922c183bef81a1f4177c8d22f5118c1'
const sizes = {
  full:'M32 / Q32',short:'M28 / Q16',large:'M128 / Q128',middle:'M56 / Q28',
  small:'M6 / Q8',padded:'M6 / Q6',eight:'M8 / Q8',finals:'Finals',
}
type Kind = keyof typeof sizes
type Site = {id:string;draw:number;end:number;label:string;kind:Kind}
const bridge = 'synthetic-wave-1'

function season(s:number):Site[] {
  const offset = (s-1)*52
  const sites:Site[] = []
  function add(w:number,kind:Kind,two=false,id='synthetic-wave-'+s+'-'+String(w).padStart(2,'0')+'-'+kind) {
    sites.push({id,kind,draw:offset+w-2,end:offset+w-1+Number(two),label:'S'+s+' W'+w+' · '+sizes[kind]})
  }
  if (s===1) {
    add(1,'short',true,'synthetic-centre')
    add(1,'full',true,'synthetic-side')
    add(6,'full',true,bridge)
  } else {
    add(1,'full',true)
    add(1,'short',true)
    add(6,'full',true)
  }
  const split = s===1 ? [11,17,27,37] : [11,27]
  const pairs = [9,19,29,34,43]
  const triples = [10,15,16,20,23,24,30,32,33,39,40,42,44,46]
  for (let w=9;w<=49;w++) {
    if ([13,25,35,47].includes(w)) add(w,'large',true)
    if ([11,17,21,27,31,37,41,45,49].includes(w)) add(w,'middle',split.includes(w))
    if (pairs.includes(w) || triples.includes(w)) {
      const eight = [15,23,32,40,46].includes(w)
      if (eight) add(w,'eight')
      add(w,'padded')
      if (!eight && triples.includes(w)) add(w,'short')
      add(w,'small')
    }
  }
  add(51,'finals',false,'synthetic-finals-'+(s-1))
  return sites
}

export const denseSites = [...season(1),...season(2)]
const order = denseSites.map(r=>r.id)
const ordinary = denseSites.filter(r=>r.kind!=='finals')
const opening = order.slice(0,2)
const planned = order.slice(3)
const automatic:TourProfile = {
  id:denseATPId,kind:'tour',label:'W52 · 136 + 2 × Finals',entry_count:0,edition_id:order[0],
  auto_entry:true,adoption_schema:'native_entry_portfolio_slot.v1',
  entryPortfolio:denseSites.map(({id:edition_id,label})=>({edition_id,label})),
}

export function readDenseATP(
  status:ImportedW52, now:number, installed:string[], portfolio:PortfolioRead,
  pending:PendingPortfolioEntry|undefined, saved:boolean,
) {
  const invalid=()=>new Error('Imported ATP schedule differs from the verified 138-event portfolio')
  const data=pending?.data, stage=data?.stage
  const active=new Set(installed)
  const exact=(keys:string[])=>installed.length===keys.length && installed.every((key,i)=>key===keys[i])
  const publicRows=new Map(portfolio.editions.map(e=>[e.edition_id,e.outcome]))
  if (active.size!==installed.length || !exact(order.filter(id=>active.has(id))) ||
      publicRows.size!==portfolio.editions.length || portfolio.editions.some(e=>!ordinary.some(r=>r.id===e.edition_id)) ||
      (data && data.schema_version!=='native_entry_portfolio_slot.v1')) throw invalid()
  if (status!=='ready') return {status}

  // Lists describe the last Saved week. During an unsaved transition
  // they may still show the preceding week instead of the new one.
  const slot=portfolio.slot
  const visible=(t:number)=>ordinary.filter(r=>r.draw-6<=t && t<=r.end)
  const matches=(t:number)=>{
    const announced=visible(t)
    return publicRows.size===announced.length && announced.every(r=>publicRows.has(r.id))
  }
  if ((!matches(now) && (saved || now===0 || !matches(now-1))) ||
      (slot && (slot[0]>now || slot[1]>2)) ||
      ordinary.some(r=>r.draw>now && publicRows.get(r.id)!=null)) throw invalid()

  // Three notices predate Schedule. The first pair is adopted in order.
  // The W6 bridge is inserted only when its W5 live Draw is made.
  if (stage==='schedule') {
    if (now!==0 || slot || !opening.every(key=>publicRows.get(key)===null) ||
        !(exact([]) || (!saved && exact(planned)))) throw invalid()
  } else if (data?.stage==='adopt-draw') {
    const index=opening.indexOf(data.edition_id ?? '')
    if (now!==0 || slot || index<0 || !opening.every((key,i)=>publicRows.get(key)===(i<index?'drawn':null)) ||
        !(exact([...opening.slice(0,index),...planned]) ||
          (!saved && exact([...opening.slice(0,index+1),...planned])))) throw invalid()
  } else {
    const due=ordinary.filter(r=>r.draw===now)
    const decisions=ordinary.filter(r=>r.draw-4<=now && now<=r.draw-2)
    // Missing pending commands must not turn a partially signed joint
    // decision or a partly drawn field into a playable Saved slot.
    if (ordinary.some(r=>r.draw<now && publicRows.get(r.id)===null) ||
        (saved && decisions.length && stage!=='decide' && (slot?.[0]!==now || slot[1]!==2)) ||
        (saved && stage!=='draw' && due.some(r=>stage==='decide'
          ? publicRows.get(r.id)!==null : publicRows.get(r.id)==null))) throw invalid()
    if (data?.stage==='decide') {
      if (!decisions.length || data.ordinal>2 || decisions.some(r=>publicRows.get(r.id)!==null) ||
          (saved && (data.ordinal===2 ? slot?.[0]!==now || slot[1]!==1 : slot && slot[0]>=now))) throw invalid()
    }
    if (data?.stage==='draw') {
      const index=due.findIndex(r=>r.id===data.edition_id)
      if (index<0 || due.some((r,i)=>!publicRows.has(r.id) || (publicRows.get(r.id)===null)!==(i>=index))) throw invalid()
    }
    if (stage?.startsWith('finals-') && now!==50 && now!==102) throw invalid()
    for (const {id,draw,end} of denseSites) {
      const outcome=publicRows.get(id)
      if (outcome==='insufficient_applications') {
        if (opening.includes(id) || active.has(id) || now<draw || now>end+Number(!saved)) throw invalid()
        continue
      }
      if (id===bridge && (now<draw || (now===draw && outcome!=='drawn'))) {
        if (active.has(id) && (saved || stage!=='draw' || data?.edition_id!==id)) throw invalid()
        continue
      }
      if (end>=now && !active.has(id) && !(!saved && stage==='draw' && data?.edition_id===id)) throw invalid()
    }
  }
  return {status,profile:automatic}
}
