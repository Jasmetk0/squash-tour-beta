// @vitest-environment node
import {describe,expect,it} from 'vitest'
import {denseATPId,denseATPSource,denseSites} from './gen2ATPDense'
import {readATPTemplate} from './gen2ATPTemplates'
import type {PendingPortfolioEntry,PortfolioRead,PortfolioStage} from './gen2ManagedTour'

const binding={schema_version:'managed_w52_template_binding.v1',profile_id:denseATPId,
  source_fingerprint:denseATPSource,status:'ready'}
const calendar={schema_version:'run_calendar.v1',start_year:2030,weeks_per_year:52,season_start_year_week:1,season_count:3}
const ids=denseSites.map(r=>r.id)
const [first,second,bridge]=ids
const planned=ids.slice(3)
const ordinary=denseSites.filter(r=>r.kind!=='finals')
const digest=async(value:unknown)=>{
  const raw=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(value)))
  return Array.from(new Uint8Array(raw),v=>v.toString(16).padStart(2,'0')).join('')
}
function action(stage:PortfolioStage,edition_id:string|null=null,ordinal=1):PendingPortfolioEntry{
  return {command_id:'validated',data:{schema_version:'native_entry_portfolio_slot.v1',stage,ordinal,edition_id}}
}
function lists(now:number,slot:PortfolioRead['slot']=null):PortfolioRead {
  return {slot,editions:ordinary.filter(r=>r.draw-6<=now && now<=r.end).map(r=>({
    edition_id:r.id,main:0,qualification:0,outcome:r.draw<now?'drawn':null,
  }))}
}
function read(now:number,roster:string[],rows:PortfolioRead,pending?:PendingPortfolioEntry,saved=true,trust=binding) {
  return readATPTemplate(trust,{calendar,season_index:Math.floor(now/52),week:1+now%52},roster,rows,pending,saved)
}
const announced=()=>{const p=lists(0);p.editions.forEach(e=>e.outcome=null);return p}

describe('import of a dense two-season synthetic ATP template',()=>{
  it('pins every site, position and draw window to the Python package',async()=>{
    expect(ids).toHaveLength(138)
    expect(await digest(ids)).toBe('75bbf1f3e1c0b5dad120b916ddbb4edba14f353843ec53df1b5ecc70ca25de75')
    expect(await digest(ordinary.map(r=>[r.id,r.draw,r.end]))).toBe('ebc6cdd6e7558a1a2c3b9ef580ed9456e82569e780758f696d96d507ac299430')
  })
  it('requires the original binding and list of announced editions',()=>{
    const schedule=action('schedule')
    expect(read(0,[],announced(),schedule).profile?.entryPortfolio?.map(r=>r.edition_id)).toEqual(ids)
    expect(read(0,[],announced(),schedule,true,{...binding,status:'saved_ancestry_required'}).profile).toBeUndefined()
    expect(()=>read(0,[],announced(),schedule,true,{...binding,source_fingerprint:'a'.repeat(64)})).toThrow()
    const foreign=announced()
    foreign.editions[0].edition_id='synthetic-foreign'
    expect(()=>read(0,[],foreign,schedule)).toThrow()
    expect(()=>read(0,planned,announced(),schedule)).toThrow()
    expect(read(0,planned,announced(),schedule,false).profile).toBeDefined()
    expect(()=>read(0,planned.slice(1),announced(),schedule,false)).toThrow()
  })
  it('accepts only the two pre-start Draws in order before joint decisions',()=>{
    const start=announced(),one=[first,...planned],pair=[first,second,...planned]
    expect(read(0,planned,start,action('adopt-draw',first)).profile).toBeDefined()
    expect(()=>read(0,planned,start,action('adopt-draw',second))).toThrow()
    expect(read(0,one,start,action('adopt-draw',first),false).profile).toBeDefined()
    expect(()=>read(0,one,start,action('adopt-draw',first))).toThrow()
    start.editions[0].outcome='drawn'
    expect(read(0,one,start,action('adopt-draw',second)).profile).toBeDefined()
    expect(()=>read(0,one,start,action('decide'))).toThrow()
    expect(read(0,pair,start,action('adopt-draw',second),false).profile).toBeDefined()
    expect(()=>read(0,[second,first,...planned],lists(0),action('decide'))).toThrow()
    expect(()=>read(0,ids,lists(0),action('decide'))).toThrow()
    expect(read(0,pair,lists(0),action('decide')).profile).toBeDefined()
    expect(read(0,pair,lists(0,[0,1]),action('decide',null,2)).profile).toBeDefined()
    expect(()=>read(0,pair,lists(0),action('decide',null,2))).toThrow()
    expect(read(0,pair,lists(0,[0,2])).profile).toBeDefined()
  })
  it('keeps hidden, early and missing outcomes from bypassing the joint slot',()=>{
    const both=[first,second,...planned]
    expect(()=>read(0,both,lists(0,[0,1]))).toThrow()
    expect(()=>read(0,both,lists(0,[1,2]))).toThrow()
    expect(()=>read(0,both,announced(),action('decide'))).toThrow()
    const preempted=lists(0,[0,2])
    preempted.editions[2].outcome='drawn'
    expect(()=>read(0,both,preempted)).toThrow()
    const future=announced()
    future.editions.push({edition_id:planned[0],main:0,qualification:0,outcome:null})
    expect(()=>read(0,[],future,action('schedule'))).toThrow()
  })
  it('inserts the bridge only at the live W5 Draw and checks its cancellation',()=>{
    const rows=lists(4,[4,2]),draw=action('draw',bridge)
    expect(read(4,planned,rows,draw).profile).toBeDefined()
    expect(read(4,[bridge,...planned],rows,draw,false).profile).toBeDefined()
    expect(()=>read(4,[bridge,...planned],rows,draw)).toThrow()
    expect(()=>read(4,planned,rows)).toThrow()
    rows.editions[0].outcome='insufficient_applications'
    expect(read(4,planned,rows).profile).toBeDefined()
    expect(()=>read(4,[bridge,...planned],rows)).toThrow()
    expect(()=>read(4,planned,rows,draw)).toThrow()
  })
  it('requires both S2 W1 Draws in S1 W52 order, and the next bridge in S2',()=>{
    const w52=lists(51,[49,2]),a='synthetic-wave-2-01-full',b='synthetic-wave-2-01-short'
    const secondYear=ids.slice(69)
    expect(read(51,secondYear,w52,action('draw',a)).profile).toBeDefined()
    expect(()=>read(51,secondYear,w52,action('draw',b))).toThrow()
    w52.editions[0].outcome='drawn'
    expect(read(51,secondYear,w52,action('draw',b)).profile).toBeDefined()
    expect(()=>read(51,secondYear,w52)).toThrow()
    w52.editions[1].outcome='drawn'
    expect(read(51,secondYear,w52).profile).toBeDefined()
    expect(read(52,secondYear,lists(52,[49,2]),action('decide')).profile).toBeDefined()
    expect(()=>read(52,secondYear.slice(1),lists(52),action('decide'))).toThrow()
    expect(()=>read(52,secondYear,lists(52),action('draw',a))).toThrow()
  })
  it('keeps an old Saved cancellation while a new decision opens in a transition Draft',()=>{
    const w2=lists(53,[53,2]),roster=ids.slice(71),next=action('decide')
    w2.editions[1].outcome='insufficient_applications'
    expect(read(54,roster,w2,next,false).profile).toBeDefined()
    expect(()=>read(54,roster,w2,next)).toThrow()
    expect(read(54,roster,lists(54,[53,2]),next).profile).toBeDefined()
    expect(()=>read(55,roster,w2,next,false)).toThrow()
  })
  it('allows each Finals cutoff only at W51 of its own season',()=>{
    for(const now of [50,102]){
      const suffix=ids.slice(now===50?68:137)
      expect(read(now,suffix,lists(now),action('finals-admission')).profile).toBeDefined()
      expect(()=>read(now,suffix.slice(1),lists(now),action('finals-admission'))).toThrow()
      expect(()=>read(now+1,suffix,lists(now+1),action('finals-admission'))).toThrow()
    }
  })
})
