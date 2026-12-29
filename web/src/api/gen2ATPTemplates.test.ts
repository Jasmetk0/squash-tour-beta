import {describe, expect, it} from 'vitest'
import {readATPTemplate} from './gen2ATPTemplates'
import type {PendingPortfolioEntry, PortfolioRead, PortfolioStage} from './gen2ManagedTour'

const opening='synthetic-template-open'
const finals='synthetic-finals'
const w1={
  season_index:0,week:1,
  calendar:{schema_version:'run_calendar.v1',weeks_per_year:52,season_start_year_week:1,start_year:2030,season_count:2},
}
const prior={
  schema_version:'managed_w52_template_binding.v1',status:'ready',profile_id:'synthetic-w52-atp-prestart-finals-v1',
  source_fingerprint:'97a6935a54173c24447aad5a572643f8fb321c0a05cd372850d6a65b73dd0e2b',
}
const live={...prior,profile_id:'synthetic-w52-atp-live-finals-v1',
  source_fingerprint:'1929f8e301e376a83069795c1c49017ad9dfe177c829bc45b763730d5120568f'}
const two={...prior,profile_id:'synthetic-w52-atp-two-seasons-finals-v1',
  source_fingerprint:'2c1bee6f810d7ab715e5ca592377ef0fa4a9db1f78bdbac253da952cdfd71763'}
const list=(edition_id=opening):PortfolioRead=>({
  slot:null,editions:[{edition_id,outcome:null,main:24,qualification:19}],
})
const pending=(stage:PortfolioStage,edition_id:string|null=null):PendingPortfolioEntry=>({
  command_id:edition_id?'native-portfolio:draw:'+edition_id:'native-portfolio:'+stage+':0:1',
  data:{schema_version:'native_entry_portfolio_slot.v1',ordinal:1,stage,edition_id},
})

describe('Imported synthetic ATP portfolios',()=>{
  it.each([[prior,'adopt-draw'],[live,'draw']] as const)('requires the correct W1 operation for %o',(binding,stage)=>{
    const active=readATPTemplate(binding,w1,[finals],list(),pending(stage,opening))
    expect(active.status).toBe('ready')
    expect(active.profile?.entryPortfolio?.map(x=>x.edition_id)).toEqual([opening,finals])
    expect(active.profile?.auto_entry).toBe(true)
    expect(active.profile?.entry_count).toBe(0)
    const wrong=stage==='draw'?'adopt-draw':'draw'
    expect(()=>readATPTemplate(binding,w1,[finals],list(),pending(wrong,opening))).toThrow()
    expect(()=>readATPTemplate(binding,{...w1,week:2},[finals],list(),pending(stage,opening))).toThrow()
    expect(()=>readATPTemplate(binding,w1,[opening,finals],list(),pending(stage,opening))).toThrow()
    expect(()=>readATPTemplate(binding,w1,[],list(),pending(stage,opening))).toThrow()
    expect(()=>readATPTemplate(binding,w1,[finals],list(),pending(stage,finals))).toThrow()
    expect(()=>readATPTemplate(binding,w1,[finals],list(),pending('decide'))).toThrow()
  })
  it.each(['saved_ancestry_required','unreviewed_generation'])('withholds the controls for %s',status=>{
    expect(readATPTemplate({...prior,status},w1,[],list(),pending('schedule'))).toEqual({status})
  })
  it.each([[prior,'adopt-draw'],[live,'draw']] as const)('still allows Save while a signed command is pending for %o',(binding,stage)=>{
    const installed=[opening,finals]
    expect(readATPTemplate(binding,w1,[finals],list(),pending('schedule'),false).status).toBe('ready')
    expect(readATPTemplate(binding,w1,installed,list(),pending(stage,opening),false).status).toBe('ready')
    for (const saved of [false,true]) {
      expect(()=>readATPTemplate(binding,w1,installed,list(),pending('schedule'),saved)).toThrow()
      expect(()=>readATPTemplate(binding,w1,[finals,opening],list(),pending(stage,opening),saved)).toThrow()
    }
  })
  it('only offers the actual decision and Draw dates in the mixed portfolio',()=>{
    const start={...w1,calendar:{...w1.calendar,season_count:3}}
    const first='synthetic-centre'
    const ids=readATPTemplate(two,start,[],list(first),pending('schedule')).profile!.entryPortfolio!.map(x=>x.edition_id)
    const decide=(ordinal:number)=>{
      const command=pending('decide')
      return {...command,data:{...command.data,ordinal}}
    }
    for (const [season_index,starts] of [[0,[20,33,45]],[1,[9,20,33,45]]] as const) {
      for (const q of starts) {
        const id='synthetic-open-'+season_index+'-'+[9,20,33,45].indexOf(q)
        const at=(week:number,command:PendingPortfolioEntry)=>readATPTemplate(
          two,{...start,season_index,week},ids,{
            ...list(id),slot:command.data.ordinal===2?[season_index*52+week-1,1]:null,
          },command)
        for (const week of [q-5,q-4,q-3]) {
          expect(at(week,decide(1)).status).toBe('ready')
          expect(at(week,decide(2)).status).toBe('ready')
          expect(()=>at(week,decide(3))).toThrow()
          expect(()=>at(week,decide(8))).toThrow()
          expect(()=>at(week,pending('draw',id))).toThrow()
        }
        expect(at(q-1,pending('draw',id)).status).toBe('ready')
        expect(()=>at(q-2,decide(1))).toThrow()
        expect(()=>at(q-1,decide(1))).toThrow()
        expect(()=>at(q,pending('draw',id))).toThrow()
        expect(()=>at(1,pending('draw',id))).toThrow()
      }
    }
    expect(()=>readATPTemplate(two,{...start,season_index:2,week:4},ids,list(first),decide(1))).toThrow()
    expect(()=>readATPTemplate(two,{...start,season_index:0,week:4},ids,list(first),decide(1))).toThrow()
  })
  it('refuses an already drawn feeder and a second decision with a stale first decision',()=>{
    const start={...w1,calendar:{...w1.calendar,season_count:3}}
    const ids=readATPTemplate(two,start,[],list('synthetic-centre'),pending('schedule')).profile!.entryPortfolio!.map(x=>x.edition_id)
    const feeder=ids[5],entries=list(feeder)
    const s2={...start,season_index:1}
    expect(()=>readATPTemplate(two,s2,[],entries)).toThrow()
    expect(()=>readATPTemplate(two,s2,ids.slice(5,9),entries)).toThrow()
    expect(readATPTemplate(two,s2,ids.slice(5),entries).status).toBe('ready')
    const draw=pending('draw',feeder),decision=pending('decide')
    decision.data.ordinal=2
    for (const slot of [null,[3,1],[55,2],[54,1]] as const) {
      expect(()=>readATPTemplate(two,{...s2,week:4},ids,{
        ...entries,slot:slot && [slot[0],slot[1]],
      },decision)).toThrow()
    }
    entries.editions[0].outcome='drawn'
    expect(()=>readATPTemplate(two,{...s2,week:8},ids,entries,draw)).toThrow()
    expect(()=>readATPTemplate(two,{...s2,week:8},ids,entries,draw,false)).toThrow()
    entries.editions[0].outcome='insufficient_applications'
    expect(()=>readATPTemplate(two,{...s2,week:8},ids.slice(6),entries,draw,false)).toThrow()
    const sealed=list('synthetic-centre')
    sealed.editions[0].outcome='drawn'
    for (const saved of [true,false]){
      expect(()=>readATPTemplate(two,start,ids.slice(1),sealed,pending('adopt-draw','synthetic-centre'),saved)).toThrow()
      expect(()=>readATPTemplate(two,start,[],sealed,pending('schedule'),saved)).toThrow()
    }
  })
  it('accepts a cancelled live opening only with the exact Saved outcome and no installed event',()=>{
    const cancelled=list()
    cancelled.editions[0].outcome='insufficient_applications'
    for (const week of [1,2,3]) {
      const current={...w1,week}
      expect(readATPTemplate(live,current,[finals],cancelled).status).toBe('ready')
      expect(()=>readATPTemplate(live,current,[opening,finals],cancelled)).toThrow()
      expect(()=>readATPTemplate(prior,current,[finals],cancelled)).toThrow()
      expect(()=>readATPTemplate(live,current,[finals],list())).toThrow()
    }
    expect(()=>readATPTemplate(live,w1,[finals],cancelled,pending('draw',opening))).toThrow()
    expect(()=>readATPTemplate(live,w1,[],cancelled,pending('schedule'))).toThrow()
    // While closing W3 the Draft can still show the Saved list. After Save the list is archived.
    const next={...w1,week:4}
    expect(readATPTemplate(live,next,[finals],cancelled,undefined,false).status).toBe('ready')
    expect(()=>readATPTemplate(live,next,[finals],cancelled)).toThrow()
    expect(readATPTemplate(live,next,[finals],{slot:null,editions:[]}).status).toBe('ready')
  })
  it('admits only the exact live Draw disappearing from a Draft or a cancelled Saved list',()=>{
    const start={...w1,calendar:{...w1.calendar,season_count:3}}
    const first='synthetic-centre'
    const ids=readATPTemplate(two,start,[],list(first),pending('schedule')).profile!.entryPortfolio!.map(x=>x.edition_id)
    const feeder=ids[5],missing=ids.slice(6),entries=list(feeder)
    const current={...start,season_index:1,week:8}
    const action=pending('draw',feeder)
    expect(readATPTemplate(two,current,missing,entries,action,false).status).toBe('ready')
    expect(()=>readATPTemplate(two,current,missing,entries,action,true)).toThrow()
    expect(()=>readATPTemplate(two,current,missing.slice(1),entries,action,false)).toThrow()
    expect(()=>readATPTemplate(two,current,missing,entries,undefined,false)).toThrow()
    entries.editions[0].outcome='drawn'
    expect(()=>readATPTemplate(two,current,missing,entries,action,false)).toThrow()
    entries.editions[0].outcome='insufficient_applications'
    for (const week of [8,9,10]) {
      const position={...current,week}
      expect(readATPTemplate(two,position,missing,entries).profile?.auto_entry).toBe(true)
      expect(()=>readATPTemplate(two,position,ids.slice(5),entries)).toThrow()
      expect(()=>readATPTemplate(two,position,missing.slice(1),entries)).toThrow()
    }
    expect(()=>readATPTemplate(two,{...current,week:7},missing,entries)).toThrow()
    expect(()=>readATPTemplate(two,{...current,week:11},missing,entries)).toThrow()
    entries.editions[0].edition_id=first
    expect(()=>readATPTemplate(two,start,ids.slice(1),entries)).toThrow()
  })
  it('refuses another profile, source, calendar, member or scope',()=>{
    for (const binding of [null,{},two,{...live,source_fingerprint:prior.source_fingerprint},
      {...prior,status:'yes'},{...prior,schema_version:'managed_w52_binding.v1'},
      {...prior,profile_id:'synthetic-w52-atp-two-seasons-v1'}])
      expect(()=>readATPTemplate(binding,w1,[],list())).toThrow()
    for (const key of ['start_year','weeks_per_year','season_start_year_week','schema_version','season_count'])
      expect(()=>readATPTemplate(prior,{...w1,calendar:{...w1.calendar,[key]:null}},[],list())).toThrow()
    for (const ids of [[finals,finals],['synthetic-foreign'],['FAX-V03-B01']])
      expect(()=>readATPTemplate(prior,w1,ids,list())).toThrow()
    expect(()=>readATPTemplate(prior,w1,[],list('synthetic-foreign'))).toThrow()
    expect(()=>readATPTemplate(prior,w1,[])).toThrow()
    expect(()=>readATPTemplate(prior,w1,[finals],list(),pending('schedule'))).toThrow()
  })
  it('keeps the first Draw and each season-specific Finals in their own positions',()=>{
    const start={...w1,calendar:{...w1.calendar,season_count:3}}
    const first='synthetic-centre'
    const ids=readATPTemplate(two,start,[],list(first),pending('schedule')).profile!.entryPortfolio!.map(x=>x.edition_id)
    expect(ids).toHaveLength(10)
    expect(readATPTemplate(two,start,ids.slice(1),list(first),pending('adopt-draw',first)).profile?.edition_id).toBe(first)
    expect(()=>readATPTemplate(two,start,ids.slice(1).reverse(),list(first),pending('adopt-draw',first))).toThrow()
    for (const s of [0,1]) {
      const week={...start,season_index:s,week:48}
      const saved='synthetic-finals-'+s
      for (const stage of ['finals-admission','finals-draw'] as const) {
        expect(readATPTemplate(two,week,ids,list(first),pending(stage)).profile?.auto_entry).toBe(true)
        expect(()=>readATPTemplate(two,{...week,week:47},ids,list(first),pending(stage))).toThrow()
        expect(()=>readATPTemplate(two,week,ids.filter(id=>id!==saved),list(first),pending(stage))).toThrow()
      }
    }
  })
})
