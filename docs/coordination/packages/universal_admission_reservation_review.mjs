// Documentation-only reviewer and synthetic reservation-ledger contract.
// No source values or edition records in output; use authorized pinned source copies.
// No allocation, player selection, commands, persistence or engine implementation.
import {parseCrosswalk,parseGeometryProfile,inspectGeometry} from "./universal_catalog_review.mjs";
const scalar=x=>/^\d+$/.test(x||"")?Number(x):null;
const daRE=/^(?:DA\b|Přímé akceptace\b|Základní (?:DA|přímé akceptace|běžné DA)\b|Běžn[áé] DA\b|Počáteční DA\b|Plánované přímé akceptace\b)/i;
function screen(p,r){
 const g=inspectGeometry(p,r);
 if(g.status!=="ko")return {status:g.status};
 const ls=p.struct.split("\n").filter(x=>x.startsWith("|")).map(l=>l.split("|").slice(1,-1).map(z=>z.trim()));
 const take=re=>ls.filter(l=>re.test(l[0]));
 const da=take(daRE),se=take(/^SE\b/),le=take(/^LE\b/),ng=take(/^NG\b/),pb=take(/^PB\b/),wc=take(/WC/);
 const t={daNone:da.length===0,daMultiple:da.length>1,daUnique:da.length===1,seLabel:!!se.length,leLabel:!!le.length,
 ngLabel:!!ng.length,pbLabel:!!pb.length,ngInDA:da.some(l=>/NG/.test(l[0]+" "+l[1]+" "+l[2])),
 conditionalWC:wc.some(l=>/podmín|A\+|conditional/i.test(l.join(" "))),combinedSELE:se.some(l=>/LE/.test(l[0]))};
 const direct=da.length===1?scalar(da[0][1]):null;
 const qvals=[...new Set(da.map(l=>scalar(l[2])))], qDirect=qvals.length===1?qvals[0]:null;
 t.mainComparable=direct!==null&&g.wcMain!==null;
 t.mainBaseEqual=t.mainComparable&&direct+g.wcMain+g.qs===g.main;
 t.mainBaseLess=t.mainComparable&&direct+g.wcMain+g.qs<g.main;
 t.mainBaseGreater=t.mainComparable&&direct+g.wcMain+g.qs>g.main;
 t.qComparable=qDirect!==null&&g.wcQ!==null;
 t.qBaseEqual=t.qComparable&&qDirect+g.wcQ===g.q;
 t.qBaseGap=t.qComparable&&!t.qBaseEqual;
 // Only literal integers, not "up to", ranges, nominal scenarios or inferred zero.
 const res=l=>l.length===1&&!/LE.*SE|SE.*LE/.test(l[0][0])?scalar(l[0][1]):null;
 const sn=res(se),ln=res(le);
 t.mainExplicitReserves=t.mainComparable&&sn!==null&&ln!==null&&!t.pbLabel&&!t.conditionalWC;
 t.mainExplicitReservesEqual=t.mainExplicitReserves&&direct+g.wcMain+g.qs+sn+ln===g.main;
 t.qGapWithSeparateNG=t.qBaseGap&&ng.length===1&&scalar(ng[0][2])!==null&&qDirect+g.wcQ+scalar(ng[0][2])===g.q;
 return {status:"ko",...t};
}
function report(profiles,rows){
 if(rows.length!==127||profiles.length!==127||new Set(rows.map(r=>r.id)).size!==127||new Set(profiles.map(p=>p.id)).size!==127)throw Error("Pinned join changed");
 const m=new Map(profiles.map(p=>[p.id,p])), total={}, byYear={};
 for(const r of rows){
   const p=m.get(r.id);if(!p)throw Error("Incomplete join");
   const t=screen(p,r), year=r.id.split("_")[1];if(!["2024","2025"].includes(year))throw Error("Unexpected year");
   for(const a of [total,byYear[year]??={}]) {
     a.editions=(a.editions||0)+1;a[t.status]=(a[t.status]||0)+1;
     for(const [k,v] of Object.entries(t))if(v===true)a[k]=(a[k]||0)+1;
   }
 }
 return {total,byYear};
}
// Synthetic proposals only. Evidence/approval strings are opaque test receipts,
// NOT release authorization. No production profile is emitted.
// A root bucket occupies seats. A child reserves a subset of its parent.
// "release" changes reservation labeling only, never creates a player or BYE.
const count=x=>Number.isSafeInteger(x)&&x>=0;
const id=x=>typeof x==="string"&&x.length>0&&x.trim()===x;
const kinds=new Set(["DA","WC","Q","SE","LE","NG","A+","OTHER"]);
const fail=code=>{throw Error(code)};
function validatePhase(phase,name){
 if(!phase||!(phase.capacity===null||count(phase.capacity))||!Array.isArray(phase.buckets)||!Array.isArray(phase.expectedBuckets))fail("phase_shape");
 const b=phase.buckets,m=new Map(),unknown=[],expected=new Map();
 for(const x of phase.expectedBuckets){if(!x||!id(x.id)||expected.has(x.id)||!kinds.has(x.kind)||!(x.parent===null||id(x.parent)))fail("expected_bucket_shape");expected.set(x.id,x);}
 if(!expected.size)fail("expected_bucket_shape");
 if(phase.capacity===null)unknown.push(name+".capacity");
 for(const x of b){
   if(!x||!id(x.id)||m.has(x.id)||!kinds.has(x.kind)||!(x.count===null||count(x.count))||
       !(x.parent===null||id(x.parent))||!(x.releaseTo===null||id(x.releaseTo))||
       !(x.condition==="none"||x.condition==="resolved"||x.condition==="unknown"))fail("bucket_shape");
   const spec=expected.get(x.id);if(!spec||spec.kind!==x.kind||spec.parent!==x.parent)fail("unexpected_bucket");
   if(name==="qualification"&&x.kind==="Q")fail("q_winner_in_q");
   if(x.count===null||x.condition==="unknown")unknown.push(name+"."+x.id);
   if(x.kind==="A+"&&x.condition==="none")fail("conditional_requires_resolution");
   m.set(x.id,x);
 }
 for(const x of expected.values())if(!m.has(x.id))unknown.push(name+".missing."+x.id);
 const roots=b.filter(x=>x.parent===null);
 if(!roots.length)fail("no_root");
 for(const x of b){
   if(x.parent!==null){
     const y=m.get(x.parent);
     if(!y||y.parent!==null||x.parent===x.id)fail("invalid_parent");
     // Q winner destinations are independent of subset reservations.
     if(x.kind==="Q"||y.kind==="Q")fail("q_subset");
   }
   if(x.releaseTo!==null){
     const y=m.get(x.releaseTo);
     if(!y||x.releaseTo===x.id||(x.parent!==null?x.releaseTo!==x.parent:y.parent!==null))fail("release_target");
     if(y.kind==="Q"||x.kind==="Q")fail("q_release");
   }
 }
 const known=l=>l.reduce((s,x)=>s+(x.count===null?0:x.count),0); // lower bound only, not inferred zero
 const bounds=known(roots);
 if(phase.capacity!==null&&bounds>phase.capacity)fail("over_capacity");
 const fullyKnown=roots.every(x=>x.count!==null);
 if(phase.capacity!==null&&fullyKnown&&bounds<phase.capacity)unknown.push(name+".unassigned");
 for(const x of roots){
   const children=b.filter(y=>y.parent===x.id);
   if(x.count!==null&&known(children)>x.count)fail("subset_over_capacity");
 }
 return {unknown,m,roots};
}
function validatePlan(plan){
 if(!plan||!id(plan.edition)||!["present","absent","unknown"].includes(plan.qMode)||
    !["approved","pending"].includes(plan.ruleApproval)||!["cleared","pending"].includes(plan.rights)||
    !["approved","pending"].includes(plan.editionApproval))fail("plan_shape");
 const M=validatePhase(plan.main,"main"), unknown=[...M.unknown];
 if(plan.main.capacity===0)fail("empty_main");
 const q=M.roots.filter(x=>x.kind==="Q");
 if(q.length!==1)fail("explicit_q_destination");
 const n=q[0].count;
 if(plan.qMode==="present"){
   const Q=validatePhase(plan.qualification,"qualification");unknown.push(...Q.unknown);
   if(n===0||plan.qualification.capacity===0)fail("empty_qualification");
   if(n!==null&&plan.qualification.capacity!==null&&n>plan.qualification.capacity)fail("q_destination_over_capacity");
 }else{
   if(plan.qualification!==null)fail("q_mode_conflict");
   if(plan.qMode==="absent"&&n!==0)fail("absent_q_needs_explicit_zero");
   if(plan.qMode==="unknown"){if(n!==null)fail("unknown_q_not_zero");unknown.push("qualification.mode");}
 }
 if(plan.ruleApproval!=="approved")unknown.push("ruleApproval");
 if(plan.rights!=="cleared")unknown.push("rights");
 if(plan.editionApproval!=="approved")unknown.push("editionApproval");
 return {status:unknown.length?"draft":"structurally_complete",unknown:unknown.sort()};
}
function releaseUnused(plan,phaseName,receipts,priorReceiptIds=[]){
 if(validatePlan(plan).status!=="structurally_complete")fail("release_from_draft");
 if(!["main","qualification"].includes(phaseName)||!Array.isArray(receipts)||!Array.isArray(priorReceiptIds))fail("receipt_shape");
 const phase=plan[phaseName];if(!phase)fail("missing_phase");
 const m=new Map(phase.buckets.map(x=>[x.id,x]));
 const seen=new Set(priorReceiptIds);if(seen.size!==priorReceiptIds.length||priorReceiptIds.some(x=>!id(x)))fail("prior_receipts");
 const sourceSeen=new Set(),delta=new Map();
 const inc=(k,n)=>delta.set(k,(delta.get(k)||0)+n);
 for(const r of receipts){
   if(!r||!id(r.id)||seen.has(r.id)||r.edition!==plan.edition||r.phase!==phaseName||!id(r.from)||sourceSeen.has(r.from)||
     !count(r.amount)||r.amount===0||!count(r.used)||r.authorityAccepted!==true||r.beforeLock!==true)fail("invalid_receipt");
   const x=m.get(r.from);if(!x||x.releaseTo===null||r.to!==x.releaseTo||r.used+r.amount>x.count)fail("invalid_release");
   if(["WC","A+"].includes(x.kind)&&r.reservePriorityResolved!==true)fail("wc_priority_unresolved");
   // Root with nested reserves needs a separately reviewed composite release.
   if(phase.buckets.some(y=>y.parent===x.id))fail("composite_release");
   seen.add(r.id);sourceSeen.add(r.from);inc(x.id,-r.amount);
   if(x.parent===null)inc(r.to,r.amount); // child releases only subset label
 }
 // No chained same-batch releases and no ambiguous interdependent receipts.
 if(receipts.some(r=>sourceSeen.has(r.to)))fail("chained_release");
 const out={...plan,[phaseName]:{...phase,buckets:phase.buckets.map(x=>({...x,count:x.count+(delta.get(x.id)||0)}))}};
 if(validatePlan(out).status!=="structurally_complete")fail("release_invalid_result");
 return {plan:out,receiptIds:[...seen].sort()};
}
function selfTest(){
 const b=(id,kind,count,parent=null,releaseTo=null,condition="none")=>({id,kind,count,parent,releaseTo,condition});
 const phase=(capacity,buckets)=>({capacity,buckets,expectedBuckets:buckets.map(({id,kind,parent})=>({id,kind,parent}))});
 const fixture=()=>({edition:"synthetic",qMode:"present",ruleApproval:"approved",rights:"cleared",editionApproval:"approved",
   main:phase(12,[b("da","DA",6),b("wc","WC",2,null,"da"),b("q","Q",2),b("se","SE",1,null,"da"),b("le","LE",1,null,"da"),b("ng","NG",1,"da","da")]),
   qualification:phase(8,[b("da","DA",6),b("wc","WC",2,null,"da")])});
 let tests=0;
 const ok=(mut,expected)=>{const p=fixture();mut(p);if(validatePlan(p).status!==expected)fail("test_status");tests++};
 const bad=(f,expected)=>{let actual;try{f()}catch(e){actual=e.message}if(actual!==expected)fail("test_expected:"+expected+":"+actual);tests++};
 const invalid=(mut,expected)=>bad(()=>{let p=fixture();mut(p);validatePlan(p)},expected);
 const receipt=(from,to,id,amount=1,used=0)=>({id,edition:"synthetic",phase:"main",from,to,amount,used,authorityAccepted:true,beforeLock:true,reservePriorityResolved:true});
 ok(()=>{},"structurally_complete");
 ok(p=>p.main.buckets[3].count=null,"draft");
 ok(p=>p.main.buckets[3].count=0,"draft");
 ok(p=>p.main.capacity=null,"draft");
 ok(p=>{p.main.buckets.splice(3,1);p.main.buckets[0].count=7},"draft");
 invalid(p=>p.main.buckets[5].kind="OTHER","unexpected_bucket");
 ok(p=>p.main.buckets[5].condition="unknown","draft");
 ok(p=>p.ruleApproval="pending","draft");ok(p=>p.rights="pending","draft");ok(p=>p.editionApproval="pending","draft");
 ok(p=>{p.qMode="absent";p.qualification=null;p.main.buckets[2].count=0;p.main.buckets[0].count=8},"structurally_complete");
 ok(p=>{p.qMode="unknown";p.qualification=null;p.main.buckets[2].count=null},"draft");
 invalid(p=>p.main.buckets[0].count=7,"over_capacity");
 invalid(p=>p.main.buckets[0].count=-1,"bucket_shape");
 invalid(p=>p.main.buckets[0].count=undefined,"bucket_shape");
 invalid(p=>p.main.buckets[5].count=7,"subset_over_capacity");
 invalid(p=>{p.main.buckets[5].parent="missing";p.main.expectedBuckets[5].parent="missing"},"invalid_parent");
 invalid(p=>{p.main.buckets[5].parent="ng";p.main.expectedBuckets[5].parent="ng"},"invalid_parent");
 invalid(p=>p.main.buckets[5].id="da","bucket_shape");
 invalid(p=>{p.main.buckets[5].kind="A+";p.main.expectedBuckets[5].kind="A+"},"conditional_requires_resolution");
 invalid(p=>p.main.buckets[5].releaseTo="wc","release_target");
 invalid(p=>{p.qualification.buckets[0].kind="Q";p.qualification.expectedBuckets[0].kind="Q"},"q_winner_in_q");
 invalid(p=>{p.main.buckets[2].kind="OTHER";p.main.expectedBuckets[2].kind="OTHER"},"explicit_q_destination");
 invalid(p=>p.qualification.capacity=1,"over_capacity");
 invalid(p=>{p.main.buckets[2].count=3;p.main.buckets[0].count=5;p.qualification=phase(2,[b("da","DA",2)])},"q_destination_over_capacity");
 invalid(p=>{p.qMode="absent";p.qualification=null},"absent_q_needs_explicit_zero");
 invalid(p=>{p.qMode="unknown";p.qualification=null;p.main.buckets[2].count=0},"unknown_q_not_zero");
 const se=receipt("se","da","r1"),wc=receipt("wc","da","r2"),ng=receipt("ng","da","r3");
 const a=releaseUnused(fixture(),"main",[se,wc]),z=releaseUnused(fixture(),"main",[wc,se]);
 if(JSON.stringify(a)!==JSON.stringify(z)||a.plan.main.buckets[0].count!==8||a.plan.main.buckets[3].count!==0)fail("conservation");tests++;
 const sub=releaseUnused(fixture(),"main",[ng]);if(sub.plan.main.buckets[0].count!==6||sub.plan.main.buckets[5].count!==0)fail("subset_release");tests++;
 const unchanged=releaseUnused(fixture(),"main",[]);if(JSON.stringify(unchanged.plan)!==JSON.stringify(fixture()))fail("implicit_release");tests++;
 bad(()=>releaseUnused(fixture(),"main",[{...wc,reservePriorityResolved:false}]),"wc_priority_unresolved");
 bad(()=>releaseUnused(fixture(),"main",[{...wc,authorityAccepted:false}]),"invalid_receipt");
 bad(()=>releaseUnused(fixture(),"main",[{...wc,beforeLock:false}]),"invalid_receipt");
 bad(()=>releaseUnused(fixture(),"main",[{...wc,amount:2,used:1}]),"invalid_release");
 bad(()=>releaseUnused(fixture(),"main",[wc,wc]),"invalid_receipt");
 bad(()=>releaseUnused(fixture(),"main",[wc],["r2"]),"invalid_receipt");
 bad(()=>releaseUnused(fixture(),"main",[{...wc,edition:"other"}]),"invalid_receipt");
 bad(()=>releaseUnused(fixture(),"main",[{...wc,phase:"qualification"}]),"invalid_receipt");
 bad(()=>{const p=fixture();p.ruleApproval="pending";releaseUnused(p,"main",[wc])},"release_from_draft");
 bad(()=>{const p=fixture();p.main.buckets[0].releaseTo="se";releaseUnused(p,"main",[receipt("da","se","r4")])},"composite_release");
 // Source screen synthetic cases: no historical numbers used.
 const row={category:"synthetic"};
 const base="| Parametr | Main | Q |\n| Účastníci / pozice | 28 / 32 | 16 / 16 |\n| BYE | 4 | 0 |\n| Q postupy | 4 | 4 |\n| Nasazení | 8 | 4 |\n| WC | 3 | 2 |";
 const st=(suffix,expected)=>{const a=screen({id:"synthetic",struct:base+suffix},row);if(!Object.entries(expected).every(([k,v])=>a[k]===v))fail("screen_contract");tests++};
 st("\n| DA | 21 | 14 |",{daUnique:true,mainBaseEqual:true,qBaseEqual:true,seLabel:false});
 st("\n| DA | 19 | 14 |\n| SE | 1 | - |\n| LE | 1 | - |",{mainBaseLess:true,mainExplicitReservesEqual:true});
 st("\n| DA | 20 | 14 |\n| DA při nulovém SE | 21 | 14 |",{daMultiple:true,mainComparable:false,qBaseEqual:true});
 st("\n| DA | 20 | 13 |\n| NG | 1 | 1 |",{qBaseGap:true,qGapWithSeparateNG:true});
 st("\n| DA včetně NG | 21 | 14 |",{ngInDA:true,mainBaseEqual:true});
 st("\n| DA | až 21 | 14 |",{mainComparable:false,qBaseEqual:true});
 st("\n| SE | 0 | 0 |",{daNone:true,mainComparable:false,qComparable:false,seLabel:true});
 return tests;
}
// NODE_CLI (not executed in connector-side V8)
export {screen,report,validatePlan,releaseUnused,selfTest};
import {pathToFileURL} from "node:url";
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 if(process.argv[2]==="--self-test")process.stdout.write(JSON.stringify({tests:selfTest()})+"\n");
 else{
   if(process.argv.length!==4)throw Error("Expected <crosswalk.md> <research-root>");
   const {readFile}=await import("node:fs/promises"),{join}=await import("node:path");
   const rows=parseCrosswalk(await readFile(process.argv[2],"utf8"));
   const profiles=await Promise.all(rows.map(async r=>parseGeometryProfile(r.id,await readFile(join(process.argv[3],"docs",r.path),"utf8"))));
   process.stdout.write(JSON.stringify({report:report(profiles,rows),tests:selfTest()},null,2)+"\n");
 }
}
