// Documentation-only synthetic temporal binding probe. No engine/data imports.
// Fictional dates, scopes, IDs and values. Never creates or approves a real edition.
// Run with node universal_temporal_binding_probe.mjs. V8 can evaluate the pure core.
const needs={
 draft:[],
 publish:["format","award_schedule","award_entitlement"],
 entry:["entry"],
 draw:["entry","seed","format"],
 award:["award_schedule","award_entitlement"],
 transition:["ranking"]
};
const clockFor={format:"edition_start",award_schedule:"award_anchor",
 award_entitlement:"award_anchor",entry:"entry_cutoff",seed:"seed_lock",ranking:"ranking_snapshot"};
function civilDay(s){
 if(typeof s!=="string"||!/^\d{4}-\d{2}-\d{2}$/.test(s)||s.startsWith("0000"))return false;
 const d=new Date(s+"T00:00:00Z");
 return Number.isFinite(d.getTime())&&d.toISOString().slice(0,10)===s;
}
function canonical(x){
 if(x===null||typeof x==="string"||typeof x==="boolean"||Number.isSafeInteger(x))return JSON.stringify(x);
 if(Array.isArray(x))return "["+x.map(canonical).join(",")+"]";
 if(x&&Object.getPrototypeOf(x)===Object.prototype)return "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canonical(x[k])).join(",")+"}";
 throw Error("not canonical specimen");
}
function copy(x){return JSON.parse(canonical(x))}
function deepFreeze(x){if(x&&typeof x==="object"){for(const v of Object.values(x))deepFreeze(v);Object.freeze(x)}return x}
function validKey(s){return typeof s==="string"&&s.length>0&&s.trim()===s}
function active(row,date){return row.from<=date&&date<row.until}
function validWindow(row){return civilDay(row.from)&&civilDay(row.until)&&row.from<row.until}
function usable(row){return row.evidence==="D"&&row.permission===true&&row.ruleApproved===true&&row.payload!==null&&row.payload!==undefined}
function resolvePolicy(catalog,binding,module){
 const clock=clockFor[module],date=binding.clocks?.[clock];
 const fail=reason=>({module,reason});
 if(!civilDay(date))return fail("missing-or-invalid-clock");
 const scope=binding.scopes?.[module];
 if(!validKey(scope))return fail("missing-scope");
 const all=catalog.filter(r=>r.module===module&&r.scope===scope);
 if(all.some(r=>!validWindow(r)||r.clock!==clock))return fail("invalid-interval-or-clock");
 const bases=all.filter(r=>r.edition===null&&active(r,date));
 // Do not prefer newest, highest priority, or the nearest earlier year.
 if(bases.length!==1)return fail(bases.length?"overlapping-base":"no-effective-base");
 const base=bases[0],local=all.filter(r=>r.edition===binding.edition&&active(r,date));
 const request=binding.exceptions?.[module];
 if(local.length>1)return fail("overlapping-exceptions");
 if(local.length&&!request)return fail("unreviewed-edition-exception");
 let resolved=base;
 if(request!==undefined){
   if(local.length!==1||local[0].id!==request||local[0].replaces!==base.id)return fail("wrong-exception-binding");
   resolved=local[0];
 }
 // An explicitly recorded exception is a complete replacement for this module
 // only; this demonstrator requires even its named base to be clear.
 if(!usable(base)||!usable(resolved))return fail("rule-evidence-approval-or-rights");
 try{
   const version=copy(resolved);
   if(binding.expected?.[module]!==canonical(version))return fail("exact-revision-not-approved");
   return {module,version,anchor:date};
 }catch{return fail("invalid-payload")}
}
function checkOperation(catalog,binding,op){
 const fail=reason=>({ok:false,blockers:[reason],resolved:{}});
 if(!Object.hasOwn(needs,op))return fail("unknown-operation");
 if(!validKey(binding?.edition)||!Array.isArray(catalog)||catalog.some(r=>!r||!validKey(r.id))||new Set(catalog.map(r=>r.id)).size!==catalog.length)return fail("invalid-identity");
 // An incomplete Draft is never an approved/published object.
 if(op==="draft")return {ok:true,blockers:[],resolved:{},draft:true};
 if(binding.editionApproved!==true)return fail("edition-not-approved");
 const rows=needs[op].map(m=>resolvePolicy(catalog,binding,m));
 const blockers=rows.filter(r=>r.reason).map(r=>r.module+":"+r.reason);
 if(blockers.length)return {ok:false,blockers,resolved:{}};
 return {ok:true,blockers:[],resolved:deepFreeze(Object.fromEntries(rows.map(r=>[r.module,{anchor:r.anchor,version:r.version}])))};
}
function selfTest(){
 const cases=[];
 const test=(label,pred)=>{if(!pred)throw Error("Failed: "+label);cases.push(label)};
 const d0="2080-01-01",d1="2080-07-01",end="2081-01-01",early="2080-06-30";
 const mk=(module,suffix,from,until,payload,extra={})=>({id:module+"@"+suffix,module,scope:"FICTION-"+module,clock:clockFor[module],from,until,edition:null,evidence:"D",permission:true,ruleApproved:true,payload,...extra});
 const cat=[mk("format",1,d0,end,{slots:8}),mk("award_schedule",1,d0,d1,{first:0}),mk("award_schedule",2,d1,end,{first:3}),mk("award_entitlement",1,d0,end,{requiresWin:true}),mk("entry",1,d0,d1,{reserved:1}),mk("entry",2,d1,end,{reserved:2}),mk("seed",1,d0,d1,{seeds:2}),mk("seed",2,d1,end,{seeds:4}),mk("ranking",1,d0,d1,{best:6}),mk("ranking",2,d1,end,{best:7})];
 const get=id=>cat.find(r=>r.id===id);
 const binding={edition:"FICTION-2080-X",editionApproved:true,scopes:Object.fromEntries(Object.keys(clockFor).map(m=>[m,"FICTION-"+m])),
 clocks:{edition_start:d1,award_anchor:d1,entry_cutoff:early,seed_lock:d1,ranking_snapshot:d1},
 expected:Object.fromEntries(["format@1","award_schedule@2","award_entitlement@1","entry@1","seed@2","ranking@2"].map(id=>[get(id).module,canonical(get(id))])),
 exceptions:{}};
 const B=(extra={})=>({...copy(binding),...extra}),mod=(module,extra)=>cat.map(r=>r.id===module?{...r,...extra}:r);
 const check=(op,c=cat,b=binding)=>checkOperation(c,b,op),has=(r,reason)=>!r.ok&&r.blockers.some(x=>x.endsWith(reason));
 test("calendar-exact-leap-day",civilDay("2080-02-29")&&!civilDay("2081-02-29")&&!civilDay("2080-02-30")&&!civilDay("2080-2-01"));
 test("half-open-endpoint",check("publish").resolved.award_schedule.version.id==="award_schedule@2");
 const earlyAward=B();earlyAward.clocks.award_anchor=early;earlyAward.expected.award_schedule=canonical(get("award_schedule@1"));
 test("zero-is-explicit",check("award",cat,earlyAward).resolved.award_schedule.version.payload.first===0);
 test("independent-deadline-and-draw-clocks",check("draw").resolved.entry.version.id==="entry@1"&&check("draw").resolved.seed.version.id==="seed@2");
 test("ranking-independent-clock",check("transition").resolved.ranking.version.id==="ranking@2");
 const unfilled=B({clocks:{},expected:{},editionApproved:false});
 test("incomplete-draft",check("draft",cat,unfilled).ok&&check("draft",cat,unfilled).draft);
 test("incomplete-not-published",has(check("publish",cat,unfilled),"edition-not-approved"));
 const noEntry=B();delete noEntry.clocks.entry_cutoff;
 test("unrelated-missing-does-not-block-publication",check("publish",cat,noEntry).ok);
 test("affected-operation-blocked",has(check("entry",cat,noEntry),"missing-or-invalid-clock"));
 const impossible=B();impossible.clocks.seed_lock="2080-04-31";
 test("invalid-calendar-day-blocked",has(check("draw",cat,impossible),"missing-or-invalid-clock"));
 const wrongScope=B();wrongScope.scopes.seed="FICTION-OTHER";
 test("no-cross-scope-fallback",has(check("draw",cat,wrongScope),"no-effective-base"));
 test("gap-not-inherited",has(check("publish",cat.filter(r=>r.id!=="award_schedule@2")),"no-effective-base"));
 test("overlap-fails-closed",has(check("publish",[...cat,mk("award_schedule",3,early,end,{first:3})]),"overlapping-base"));
 test("reversed-date-window",has(check("publish",mod("award_schedule@2",{until:d0})),"invalid-interval-or-clock"));
 test("wrong-anchor-kind",has(check("entry",mod("entry@1",{clock:"edition_start"})),"invalid-interval-or-clock"));
 test("rights-separate",has(check("publish",mod("award_schedule@2",{permission:false})),"rule-evidence-approval-or-rights"));
 test("rule-approval-separate",has(check("publish",mod("award_schedule@2",{ruleApproved:false})),"rule-evidence-approval-or-rights"));
 for(const evidence of ["O","N","R"])test("not-D-"+evidence,has(check("publish",mod("award_schedule@2",{evidence})),"rule-evidence-approval-or-rights"));
 test("unknown-not-zero",has(check("publish",mod("award_schedule@2",{payload:null})),"rule-evidence-approval-or-rights"));
 test("exact-approval-changed-payload",has(check("publish",mod("award_schedule@2",{payload:{first:4}})),"exact-revision-not-approved"));
 const differentExpected=B();differentExpected.expected.award_schedule=canonical(get("award_schedule@1"));
 test("stale-explicit-version",has(check("publish",cat,differentExpected),"exact-revision-not-approved"));
 const ex=mk("seed","EDX",d1,end,{seeds:2},{edition:binding.edition,replaces:"seed@2"});
 test("exception-not-automatic",has(check("draw",[...cat,ex]),"unreviewed-edition-exception"));
 const withEx=B();withEx.exceptions.seed=ex.id;withEx.expected.seed=canonical(ex);
 const changed=check("draw",[...cat,ex],withEx);
 test("exact-edition-exception",changed.ok&&changed.resolved.seed.version.id===ex.id&&changed.resolved.entry.version.id==="entry@1");
 test("wrong-exception-base",has(check("draw",[...cat,{...ex,replaces:"seed@1"}],withEx),"wrong-exception-binding"));
 test("ambiguous-edition-exception",has(check("draw",[...cat,ex,{...ex,id:"seed@EDY"}],withEx),"overlapping-exceptions"));
 const other=B({edition:"FICTION-2080-Y"});
 test("exception-isolated-to-edition",check("draw",[...cat,ex],other).resolved.seed.version.id==="seed@2");
 test("unknown-requested-exception",has(check("draw",cat,withEx),"wrong-exception-binding"));
 test("identity-corruption-blocks-draft",!check("draft",[...cat,{...cat[0]}],unfilled).ok);
 // Existing accepted result is a detached, frozen serializable snapshot.
 const cloned=copy(cat),result=check("publish",cloned),before=canonical(result.resolved);
 cloned.find(r=>r.id==="award_schedule@2").payload.first=999;
 test("accepted-snapshot-detached",canonical(result.resolved)===before&&Object.isFrozen(result.resolved.award_schedule.version.payload));
 test("catalog-order-independent",canonical(check("draw",[...cat].reverse()).resolved)===canonical(check("draw").resolved));
 test("canonical-key-order-independent",canonical({b:1,a:2})===canonical({a:2,b:1}));
 return cases;
}
// NODE_CLI (not executed in connector-side V8)
process.stdout.write(JSON.stringify({passed:selfTest().length,tests:selfTest()},null,2)+"\n");
