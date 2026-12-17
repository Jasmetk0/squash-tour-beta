// Read-only documentation probe for source calendar vs Run phase placement.
// Existing authorized local evidence only. No raw dates, IDs or schedules in output.
// ATP V1 archive mapping is a narrow comparison port of pinned Python (not runtime).
const DAY=86400000;
function civil(s){
 if(typeof s!=="string"||!/^\d{4}-\d{2}-\d{2}$/.test(s))throw Error("civil date");
 const t=Date.parse(s+"T00:00:00Z");
 if(!Number.isFinite(t)||new Date(t).toISOString().slice(0,10)!==s)throw Error("civil date");
 return t;
}
function iso(t){
 const weekday=new Date(t).getUTCDay()||7,th=t+(4-weekday)*DAY,year=new Date(th).getUTCFullYear();
 return [year,Math.floor((th-Date.UTC(year,0,1))/(7*DAY))+1];
}
function key(w){return w.join(":")}
function weekCounts(start,end){
 const a=civil(start),b=civil(end);
 if(b<a||b-a>366*DAY)throw Error("window");
 const m=new Map();
 for(let t=a;t<=b;t+=DAY){const w=iso(t),k=key(w);if(!m.has(k))m.set(k,{week:w,days:0});m.get(k).days++}
 return [...m.values()];
}
function archiveMap(p){
 const counts=weekCounts(p.start_date,p.end_date),days=counts.reduce((s,x)=>s+x.days,0),touched=counts.map(x=>x.week);
 if(!Number.isInteger(p.atp_season_year)||p.atp_season_year<1990||p.atp_season_year>2026||typeof p.series_id!=="string"||!p.series_id||days<5||days>14||touched.length>3||touched.at(-1)[0]!==p.atp_season_year)throw Error("unreviewed archive window");
 let mapped;
 if(days<=8){const max=Math.max(...counts.map(x=>x.days));mapped=counts.filter(x=>x.days===max).map(x=>x.week);if(mapped.length!==1)throw Error("ambiguous majority")}
 else if(touched.length===2||touched.length===3)mapped=touched;
 else throw Error("unreviewed long interval");
 const w53=touched.some(x=>x[1]===53),known=p.atp_season_year===2010&&p.series_id==="brisbane";
 if(w53!==known||mapped.some(x=>x[1]>52)||mapped.at(-1)[0]!==p.atp_season_year)throw Error("unreviewed W53 or year");
 return {mapped,touched,days,compressed:touched.length>mapped.length,finishOutside:!mapped.some(x=>key(x)===key(touched.at(-1))),openingOutside:!mapped.some(x=>key(x)===key(touched[0])),
 crossISO:touched[0][0]!==touched.at(-1)[0],crossCivil:p.start_date.slice(0,4)!==p.end_date.slice(0,4),w53,three:mapped.length===3};
}
function isoSet(dates){return [...new Set(dates.map(d=>key(iso(civil(d)))))].map(k=>k.split(":").map(Number)).sort((a,b)=>a[0]-b[0]||a[1]-b[1])}
function same(a,b){return JSON.stringify(a)===JSON.stringify(b)}
function ordinal(clock,year,week){
 const {W,offset,start,seasons}=clock;
 if(![W,offset,start,seasons,year,week].every(Number.isSafeInteger)||W<1||offset<1||offset>W||start<0||seasons<1||year<0||week<1||week>W)throw Error("invalid Run clock/position");
 const n=(year-start)*W+week-offset;
 if(!Number.isSafeInteger(n)||n<0||n>=seasons*W)return null;
 return n;
}
function reviewCalendar(calendar,phaseFiles,gs){
 const rows=calendar.entities.filter(x=>x.entity_kind==="tennis.calendar.occurrence.reference.v1"&&x.payload.atp_season_year>=2000&&x.payload.atp_season_year<=2026);
 const map=new Map(),yearCounts={},total={rows:0,one:0,two:0,three:0,compressed:0,openingOutside:0,finishOutside:0,crossISO:0,crossCivil:0,w53:0,provisional:0,storedIsoMatches:0};
 for(const e of rows){
   const p=e.payload,m=archiveMap(p),id=e.source_entity_id;
   if(id!=="atp_"+p.atp_season_year+"_"+p.series_id||map.has(id))throw Error("invalid canonical identity");
   const stored=p.iso_weeks_occupied.map(w=>[w.iso_year,w.iso_week]);
   if(!same(stored,m.touched))throw Error("stored ISO windows disagree");
   map.set(id,{p,m});yearCounts[p.atp_season_year]=(yearCounts[p.atp_season_year]||0)+1;
   total.rows++;total[["","one","two","three"][m.mapped.length]]++;total.storedIsoMatches++;
   for(const k of ["compressed","openingOutside","finishOutside","crossISO","crossCivil","w53"])total[k]+=Number(m[k]);
   total.provisional+=Number(p.year_source_state==="provisional_published_schedule");
 }
 const phase=[],seen=new Set(),byYear={};
 for(const f of phaseFiles){
   const y=f.atp_season_year;
   if(Object.hasOwn(byYear,y)||f.sporting_schedule_installed!==false)throw Error("unexpected phase input");
   const a={canonical:yearCounts[y],rows:0,observedQ:0,explicitNoQ:0,unknownQ:0,rowsWithScheduledEvidence:0,overlap:0,priorISOYearQ:0,priorCivilYearQ:0,overlapAndPrior:0,sourceDisagreement:0,observedOpeningOutside:0,sourceFinishOutside:0,three:0,iso53Q:0,janStartOutsideQ:0,offset37OutsideQ:0};
   for(const r of f.occurrences){
     if(seen.has(r.occurrence_id))throw Error("duplicate phase identity");seen.add(r.occurrence_id);
     const z=map.get(r.occurrence_id);
     if(!z||z.p.atp_season_year!==y||z.p.series_id!==r.series_id||z.p.category_id!==r.category_id||z.p.start_date!==r.main_start_date||z.p.end_date!==r.main_end_date||!same(z.m.mapped,r.main_year_weeks))throw Error("phase/archive join mismatch");
     const evidence=r.qualifying_date_evidence;
     if(!Array.isArray(evidence)||evidence.some(d=>!["played","scheduled"].includes(d.status)))throw Error("unexpected Q evidence type");
     const played=evidence.filter(d=>d.status==="played"),q=isoSet(played.map(d=>d.date));
     if(!same(q,r.observed_qualifying_iso_weeks))throw Error("observed Q ISO mismatch");
     const noQ=r.qualification_status==="not_applicable_no_onsite_qualifying";
     const prior=q.some(w=>w[0]<y),overlap=q.some(w=>z.m.mapped.some(m=>key(m)===key(w)));
     const q53=q.some(w=>w[1]===53);
     const outside=(clock)=>q.some(w=>w[1]>clock.W||ordinal(clock,...w)===null);
     a.rows++;a.observedQ+=Number(q.length>0);a.explicitNoQ+=Number(!q.length&&noQ);a.unknownQ+=Number(!q.length&&!noQ);
     a.rowsWithScheduledEvidence+=Number(evidence.some(d=>d.status==="scheduled"));
     a.overlap+=Number(overlap);a.priorISOYearQ+=Number(prior);a.priorCivilYearQ+=Number(played.some(d=>Number(d.date.slice(0,4))<y));a.overlapAndPrior+=Number(prior&&overlap);
     a.iso53Q+=Number(q53);a.janStartOutsideQ+=Number(outside({W:52,offset:1,start:y,seasons:2}));a.offset37OutsideQ+=Number(outside({W:52,offset:37,start:y-1,seasons:2}));
     a.sourceDisagreement+=Number(!!r.source_disagreement);
     if(r.main_opening_play_evidence){const o=r.main_opening_play_evidence;
       if(!same(iso(civil(o.date)),o.observed_iso_week))throw Error("opening week mismatch");
       a.observedOpeningOutside+=Number(o.status==="played"&&!z.m.mapped.some(m=>key(m)===key(o.observed_iso_week)));
     }
     if(r.source_finish_iso_week&&!same(r.source_finish_iso_week,z.m.touched.at(-1)))throw Error("source finish mismatch");
     a.sourceFinishOutside+=Number(z.m.finishOutside);a.three+=Number(z.m.three);
   }
   byYear[y]=a;phase.push(a);
 }
 const phaseTotals=Object.fromEntries(Object.keys(phase[0]).map(k=>[k,phase.reduce((s,x)=>s+x[k],0)]));
 const g={inventory:0,played:0,cancelled:0,unreviewed:0,modern:0,mainOver14:0,threeIsoWeeks:0,qualificationSharedMainWeek:0,planObservedSeparate:0,sourceNotPreviewed:0};
 for(const x of gs.inventory.filter(x=>x.year>=2000&&x.year<=2026)){g.inventory++;if(!["played","cancelled","unreviewed"].includes(x.status))throw Error("unexpected GS status");g[x.status]++}
 for(const x of gs.editions){
   if(x.year!==2024&&x.year!==2025)continue;
   const m=weekCounts(x.main.start,x.main.end),q=weekCounts(x.qualification.start,x.qualification.end);
   const weeks=m.map(w=>w.week),qWeeks=q.map(w=>w.week);
   if(!same(weeks,x.main.iso_weeks.map(w=>[w.year,w.week]))||!same(qWeeks,x.qualification.iso_weeks.map(w=>[w.year,w.week])))throw Error("GS calendar week mismatch");
   g.modern++;g.mainOver14+=Number(m.reduce((s,w)=>s+w.days,0)>14);g.threeIsoWeeks+=Number(weeks.length===3);
   g.qualificationSharedMainWeek+=Number(qWeeks.some(w=>weeks.some(v=>key(w)===key(v))));
   g.planObservedSeparate+=Number(Array.isArray(x.original_published_qualification)&&x.original_published_qualification.length>0);
   g.sourceNotPreviewed+=Number(x.schedule_status==="not_previewed");
 }
 return {ATPMain:total,phaseByYear:byYear,phaseTotals,GS:g};
}
// Synthetic phase placement guard: dates are already reviewed Run positions.
// No ISO date translation, slot scheduling, engine calls or prestart mutation.
// A dependency edge requires strictly earlier slot; simultaneous independent
// nodes are permitted. Explicit no-Q is distinct from an unknown Q mode.
function phasePlan(clock,mode,nodes,{draft=false}={}){
 const fail=reason=>({ok:false,reason});
 if(!["required","no-Q","unknown"].includes(mode)||!Array.isArray(nodes)||nodes.some(n=>!n||typeof n.id!=="string"||!n.id||!["Q","MAIN"].includes(n.phase))||new Set(nodes.map(n=>n.id)).size!==nodes.length)return fail("identity");
 if(mode==="no-Q"&&nodes.some(n=>n.phase==="Q"))return fail("unexpected-Q");
 if(draft){
  const known=v=>v!==null&&v!==undefined;
  try{ordinal(clock,clock.start,clock.offset)}catch{return fail("invalid-clock")}
  for(const n of nodes){
   if(known(n.year)&&(!Number.isSafeInteger(n.year)||n.year<0)||known(n.week)&&(!Number.isSafeInteger(n.week)||n.week<1||n.week>clock.W)||known(n.slot)&&(!Number.isSafeInteger(n.slot)||n.slot<0))return fail("invalid-draft-position");
   if(known(n.year)&&known(n.week)&&ordinal(clock,n.year,n.week)===null)return fail("outside-horizon");
   if(known(n.after)&&(!Array.isArray(n.after)||n.after.some(d=>typeof d!=="string"||!d||d===n.id)||new Set(n.after).size!==n.after.length))return fail("invalid-draft-dependency");
  }
  return {ok:true,draft:true};
 }
 if(mode==="unknown")return fail("Q-unresolved");
 if(!nodes.some(n=>n.phase==="MAIN"))return fail("missing-main");
 if(mode==="required"&&!nodes.some(n=>n.phase==="Q"))return fail("missing-Q");
 let slots=new Map();
 for(const n of nodes){
   if(n.reviewed!==true||!Number.isSafeInteger(n.slot)||n.slot<0||!Array.isArray(n.after))return fail("incomplete");
   let pos;try{pos=ordinal(clock,n.year,n.week)}catch{return fail("invalid-position")}
   if(pos===null)return fail("outside-horizon");
   slots.set(n.id,[pos,n.slot]);
 }
 const earlier=(a,b)=>a[0]<b[0]||(a[0]===b[0]&&a[1]<b[1]);
 for(const n of nodes)for(const d of n.after)if(!slots.has(d)||!earlier(slots.get(d),slots.get(n.id)))return fail("dependency");
 // This bounded synthetic fixture models a Main draw after ALL qualifying
 // terminal nodes, not a general graph or an engine match planner.
 if(mode==="required"){
   const qq=nodes.filter(n=>n.phase==="Q"),mm=nodes.filter(n=>n.phase==="MAIN");
   if(mm.some(n=>qq.some(q=>!earlier(slots.get(q.id),slots.get(n.id)))))return fail("Q-before-main");
 }
 return {ok:true,draft:false};
}
function selfTest(){
 let n=0;const check=(v,name)=>{if(!v)throw Error("Failed "+name);n++};
 const raises=f=>{try{f();return false}catch{return true}};
 check(same(iso(civil("2021-01-01")),[2020,53]),"ISO vs civil year");
 check(same(iso(civil("2024-12-30")),[2025,1]),"ISO new year");
 check(raises(()=>civil("2025-02-29")),"invalid day");
 check(weekCounts("2024-02-28","2024-03-01").reduce((s,w)=>s+w.days,0)===3,"leap day");
 const main=(start_date,end_date)=>({atp_season_year:2024,series_id:"fiction",start_date,end_date});
 check(archiveMap(main("2024-04-07","2024-04-14")).compressed,"Sunday boundary");
 check(archiveMap(main("2024-04-08","2024-04-15")).finishOutside,"Monday finish");
 check(raises(()=>archiveMap(main("2024-04-11","2024-04-18"))),"tie rejected");
 check(raises(()=>archiveMap(main("2024-04-01","2024-04-15"))),"15 day archive limit");
 check(archiveMap(main("2024-04-07","2024-04-16")).three,"three-week review");
 check(raises(()=>archiveMap({atp_season_year:2020,series_id:"fiction",start_date:"2020-12-27",end_date:"2020-12-31"})),"no W53 fallback");
 const c={W:52,offset:1,start:2080,seasons:2},shift={W:52,offset:37,start:2079,seasons:2},fax={W:61,offset:37,start:2080,seasons:2};
 check(ordinal(c,2080,52)===51&&ordinal(c,2081,1)===52,"rollover");
 check(ordinal(c,2079,52)===null,"prestart outside");
 check(ordinal(shift,2079,52)===15&&ordinal(shift,2080,1)===16,"shifted rollover");
 check(ordinal(fax,2080,61)===24&&ordinal(fax,2081,1)===25,"W61 independent");
 check(raises(()=>ordinal(c,2080,53)),"W53 invalid");
 check(raises(()=>ordinal(c,2080,0)),"W00 invalid");
 const q={id:"q",phase:"Q",year:2080,week:52,slot:1,reviewed:true,after:[]},m={id:"m",phase:"MAIN",year:2081,week:1,slot:0,reviewed:true,after:["q"]};
 check(phasePlan(c,"required",[q,m]).ok,"cross-season Q dependency");
 check(phasePlan(c,"required",[m,q]).ok,"input order independent");
 check(phasePlan(c,"required",[q,{...m,year:q.year,week:q.week,slot:2}]).ok,"same week ordered slots");
 check(!phasePlan(c,"required",[q,{...m,year:q.year,week:q.week,slot:1}]).ok,"same slot dependency invalid");
 check(!phasePlan(c,"required",[{...q,year:2079},m]).ok,"no fabricated prior week");
 check(!phasePlan(c,"required",[q,{...m,after:["unknown"]}]).ok,"missing dependency");
 check(!phasePlan(c,"required",[{...q,after:["m"]},m]).ok,"cycle or back edge");
 check(!phasePlan(c,"required",[m]).ok,"required Q missing");
 check(phasePlan(c,"no-Q",[{...m,after:[]}]).ok,"explicit no-Q");
 check(!phasePlan(c,"no-Q",[q,m]).ok,"no fake Q");
 check(phasePlan(c,"unknown",[],{draft:true}).ok&&!phasePlan(c,"unknown",[]).ok,"unknown draft only");
 check(phasePlan(c,"required",[{id:"q",phase:"Q",year:2080,week:null}],{draft:true}).ok,"partial draft position");
 check(!phasePlan(c,"required",[{...q,week:0}],{draft:true}).ok,"invalid position not valid draft");
 check(!phasePlan(c,"required",[{...q,year:2079}],{draft:true}).ok,"out-of-horizon is not a Run slot");
 check(!phasePlan(c,"required",[{...q,after:["q"]}],{draft:true}).ok,"malformed dependency not safe draft");
 check(!phasePlan(c,"required",[q,{...m,reviewed:false}]).ok,"unreviewed projection");
 check(!phasePlan(c,"required",[q,{...m,week:53}]).ok,"invalid position");
 check(phasePlan(c,"required",[q,{...q,id:"q2"},m]).ok,"independent same-slot nodes");
 return n;
}
// NODE_CLI (not executed in connector-side V8)
if(process.argv[2]==="--self-test")process.stdout.write(JSON.stringify({tests:selfTest()})+"\n");
else{
 if(process.argv.length!==10)throw Error("Expected <calendar.json> <phase2020.json> ... <phase2025.json> <GS-calendar.json>");
 const {readFile}=await import("node:fs/promises");
 const [calendar,...rest]=await Promise.all(process.argv.slice(2).map(async p=>JSON.parse(await readFile(p,"utf8"))));
 process.stdout.write(JSON.stringify({report:reviewCalendar(calendar,rest.slice(0,6),rest[6]),tests:selfTest()},null,2)+"\n");
}
