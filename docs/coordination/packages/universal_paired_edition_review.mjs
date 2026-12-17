// Documentation-only pilot binding reviewer. Reuses existing, read-only parsers.
// Existing authorized local source copies only. Never fetches, imports or writes
// sports data. Output is bounded review metadata (IDs already in the crosswalk,
// flags/equality/coverage), never historical numerical vectors, dates or profiles.
const series=["brisbane","grand_slam_australian_open","montpellier","dallas","rotterdam","cincinnati","atp_finals","next_gen_atp_finals"];
function relation(a,b){
 if(a===null||a===undefined||b===null||b===undefined)return "unresolved";
 return a===b?"same":"different";
}
function tableEqual(a,b){
 if(!a||!b)return false;
 return JSON.stringify(Object.entries(a).sort())===JSON.stringify(Object.entries(b).sort());
}
function one(rows,fn,label){
 const matches=rows.filter(fn);
 if(matches.length!==1)throw Error("Missing or duplicate "+label);
 return matches[0];
}
function unique(arr,key){
 if(!Array.isArray(arr)||arr.some(x=>typeof x?.[key]!=="string")||new Set(arr.map(x=>x[key])).size!==arr.length)throw Error("Invalid input identities");
}
function validateSelection(selection){
 if(!Array.isArray(selection)||!selection.length||new Set(selection).size!==selection.length||selection.some(s=>typeof s!=="string"||!/^[a-z0-9_]+$/.test(s)))throw Error("Invalid series selection");
 return selection;
}
function selectRows(cross,parseCrosswalk,selection=series){
 validateSelection(selection);
 const rows=parseCrosswalk(cross).filter(r=>selection.includes(r.id.slice(9)));
 if(rows.length!==selection.length*2||selection.some(s=>![2024,2025].every(y=>rows.filter(r=>r.id==="atp_"+y+"_"+s).length===1)))throw Error("Missing representative rows");
 return rows.map(r=>{
   const line=one(cross.split("\n"),l=>l.startsWith("| [`"+r.id+"`]"),"crosswalk row");
   const cells=line.split("|").map(t=>t.trim()),dates=cells[3]?.match(/\d{4}-\d{2}-\d{2}/g);
   if(dates?.length!==2||cells[2]!==r.category)throw Error("Invalid crosswalk archive window");
   return {...r,archiveStart:dates[0],archiveEnd:dates[1]};
 });
}
function flagsFor(g,a,e,entryGate,phase){
 let flags=["approved-W52-phase-projection","historical-rule-applicability","exact-edition-approval","source-rights","native-GenII-acceptance"];
 if(g.status==="unresolved"||a.status==="unresolved")flags.push("shape-or-award-unresolved");
 if(entryGate!=="✓")flags.push(entryGate==="?"?"entry-evidence-missing":"entry-evidence-qualified");
 if(g.status==="ko"){
  if(!g.qSeedAligned)flags.push("Q-seeding-adaptation");
  if(g.wcQ>0)flags.push("Q-WC-reservation");
  if(g.wcMain===null)flags.push("conditional-Main-WC");
  if(e.status==="different")flags.push("rank-reference-adaptation");
  else if(e.status!=="same"&&e.status!=="special")flags.push("rank-reference-unresolved");
 }else if(g.status==="group")flags.push("selection-and-eligibility-snapshot");
 if(a.flags?.bye)flags.push("BYE-award-entitlement");
 if(a.flags?.wc)flags.push("WC-award-entitlement");
 if(a.flags?.star)flags.push("award-note-unresolved");
 if(phase.crossYearQ)flags.push("prestart-or-prior-season-Q");
 if(phase.crossPhaseConflict)flags.push("phase-source-disagreement");
 if(phase.multiWeekMain)flags.push("multiweek-stage-slots");
 if(phase.plannedObservedSeparate)flags.push("planned-v-observed-Q");
 return flags;
}
function buildReview(input,deps){
 const {cross,profiles,installed,phaseFiles,gsCalendar,gsDraw,gsRules,selection=series}=input;
 const rows=selectRows(cross,deps.parseCrosswalk,selection);
 unique(profiles,"id");unique(installed,"occurrence_id");
 if(profiles.length!==rows.length)throw Error("Unexpected pilot source count");
 const by=profiles.map(p=>deps.parseEntryProfile(p.id,p.source));
 const entry=deps.auditEntry(by,rows);
 const phase=phaseFiles.flatMap(f=>f.occurrences.map(x=>({...x,sourceScheduleInstalled:f.sporting_schedule_installed})));
 unique(phase,"occurrence_id");unique(gsCalendar.editions,"occurrence_id");unique(gsDraw.editions,"occurrence_id");unique(gsRules.edition_bindings,"occurrence_id");
 const intermediate=[];
 for(const r of rows){
   const source=one(profiles,p=>p.id===r.id,"source profile");
   const ep=one(by,p=>p.id===r.id,"entry profile");
   const e=one(entry,p=>p.id===r.id,"entry screen");
   const gates=ep.header.split("|").map(t=>t.trim()).slice(3,12);
   if(gates.length!==9||gates.some(x=>!["✓","✓*","?"].includes(x)))throw Error("Invalid research coverage gates");
   const g=deps.inspectGeometry(deps.parseGeometryProfile(r.id,source.source),r),a=deps.inspectPoints(source,g,r.category);
   const v=installed.find(x=>x.occurrence_id===r.id);
   let i={status:"absent"};
   if(v&&g.status==="ko"&&a.status==="ko"){
     i={status:"reference-only",geometry:v.main_entrants===g.main&&v.qualification_entrants===g.q&&v.qualifier_spots===g.qs&&v.byes===g.mb&&v.seeds_count===g.ms,
       award:tableEqual(v.main_points,a.main)&&tableEqual(v.qualification_points,a.q)&&v.ranked===true,
       mainWC:relation(v.wild_cards,g.wcMain),explicitQSeedField:Object.hasOwn(v,"qualification_seeds_count")};
   } else if(v&&g.status==="group"&&a.status==="group"){
     i={status:"reference-only",geometry:v.group_count===2&&v.group_size===4&&v.advancing_per_group===2,
       award:tableEqual(v.knockout_stage_points,a.main)&&v.played_group_win_points===a.group_win&&v.ranked===a.ranked};
   } else if(v)i={status:"reference-unresolved"};
   let ph,gs=null;
   if(r.category==="grand_slam"){
     const c=one(gsCalendar.editions,x=>x.occurrence_id===r.id,"GS calendar");
     const d=one(gsDraw.editions,x=>x.occurrence_id===r.id,"GS draw");
     const b=one(gsRules.edition_bindings,x=>x.occurrence_id===r.id,"GS rule binding");
     const y=one(gsRules.years,x=>x.year===b.rule_year,"GS rule year");
     ph={kind:"GS source-only",archiveMatch:c.main.start===r.archiveStart&&c.main.end===r.archiveEnd&&gsCalendar.category.category_id===r.category&&c.year===Number(r.id.slice(4,8)),
       sourceScheduleInstalled:c.schedule_status!=="not_previewed"?null:false,crossYearQ:[c.qualification.start,c.qualification.end].some(d=>typeof d==="string"&&d.slice(0,4)!==r.id.slice(4,8)),crossPhaseConflict:false,multiWeekMain:c.main.iso_weeks.length>1,plannedObservedSeparate:Array.isArray(c.original_published_qualification)&&c.original_published_qualification.length>0};
     gs={geometry:g.status==="ko"&&d.main.draw_capacity===g.physical&&d.main.entrants===g.main&&d.main.seeds===g.ms&&d.main.byes===g.mb&&d.qualification.draw_capacity===g.q&&d.qualification.qualifier_spots===g.qs,
       award:a.status==="ko"&&tableEqual(y.main_points,a.main)&&tableEqual(y.qualification_points,a.q),sourceOnly:b.profile_status==="source_evidence_only_not_imported"};
   }else{
     const x=one(phase,x=>x.occurrence_id===r.id,"ATP phase");
     ph={kind:"ATP archive/observations",archiveMatch:x.category_id===r.category&&x.main_start_date===r.archiveStart&&x.main_end_date===r.archiveEnd,
       sourceScheduleInstalled:typeof x.sourceScheduleInstalled==="boolean"?x.sourceScheduleInstalled:null,crossYearQ:x.qualifying_date_evidence.some(d=>d.date.slice(0,4)!==r.id.slice(4,8)),crossPhaseConflict:!!x.source_disagreement,multiWeekMain:x.main_year_weeks.length>1,plannedObservedSeparate:false};
   }
   if(!ph.archiveMatch)throw Error("Pinned archive evidence no longer matches crosswalk");
   const record={id:r.id,category:r.category,shape:g.status,nominalAward:a.status,entryGate:gates[3],
    awardGate:gates[6],rankReference:e.status,rankReferenceQualified:e.qualified,qSeeds:g.status==="ko"?(g.qSeedAligned?"aligned":"differs"):"not-applicable",
    mainWC:g.status==="ko"?(g.wcMain===null?"unresolved":"numeric"):"not-applicable",
    qWC:g.status==="ko"?(g.wcQ===null?"unresolved":g.wcQ>0?"positive":"explicit-zero"):"not-applicable",
    annotations:["bye","wc","star"].filter(k=>a.flags?.[k]>0),installed:i,phase:ph,gs,
    state:"review-draft-only",flags:flagsFor(g,a,e,gates[3],ph)};
   intermediate.push({record,g,a});
 }
 const pairs=selection.map(s=>{
   const x=one(intermediate,z=>z.record.id==="atp_2024_"+s,"2024 edition");
   const y=one(intermediate,z=>z.record.id==="atp_2025_"+s,"2025 edition");
   const bothKO=x.g.status==="ko"&&y.g.status==="ko";
   const bothGroup=x.g.status==="group"&&y.g.status==="group";
   const field=(k)=>bothKO?relation(x.g[k],y.g[k]):bothGroup?"not-applicable":"unresolved";
   return {series:s,category:relation(x.record.category,y.record.category),geometry:relation(x.g.geometry,y.g.geometry),
     award:relation(x.a.signature,y.a.signature),conditional:!x.a.signature||!y.a.signature?"unresolved":
       relation(JSON.stringify(x.a.conditions||[]),JSON.stringify(y.a.conditions||[])),
     mainWC:field("wcMain"),qWC:field("wcQ"),mainSeed:field("ms"),qSeed:field("qseed"),entryClock:"separate-review",
     bindingApproval:"separate-per-edition"};
 });
 const records=intermediate.map(x=>x.record);
 const count=fn=>records.filter(fn).length;
 return {records,pairs,summary:{records:records.length,pairs:pairs.length,recognizedShape:count(x=>x.shape!=="unresolved"),recognizedAward:count(x=>x.nominalAward!=="unresolved"),
  samePairGeometry:pairs.filter(x=>x.geometry==="same").length,samePairAward:pairs.filter(x=>x.award==="same").length,samePairGeometryAndAward:pairs.filter(x=>x.geometry==="same"&&x.award==="same").length,
  installedReference:count(x=>x.installed.status==="reference-only"),installedGeometryMatches:count(x=>x.installed.geometry===true),installedAwardMatches:count(x=>x.installed.award===true),
  installedKOWithoutQSeed:count(x=>x.installed.explicitQSeedField===false),
  gsDrawMatches:count(x=>x.gs?.geometry===true),gsAwardMatches:count(x=>x.gs?.award===true),
  qSeedDiffers:count(x=>x.qSeeds==="differs"),qWCPositive:count(x=>x.qWC==="positive"),mainWCUnresolved:count(x=>x.mainWC==="unresolved"),
  ordinarySeparateRankDates:count(x=>x.rankReference==="different"),ordinarySameRankDates:count(x=>x.rankReference==="same"),ordinaryUnresolvedRankDates:count(x=>["missing_label","nonunique_date"].includes(x.rankReference)),
  annotatedAward:count(x=>x.annotations.length>0),entryMissing:count(x=>x.entryGate==="?"),entryQualified:count(x=>x.entryGate==="✓*"),entryCovered:count(x=>x.entryGate==="✓"),
  archiveMatches:count(x=>x.phase.archiveMatch),sourceSchedulesMarkedNotInstalled:count(x=>x.phase.sourceScheduleInstalled===false),sourceSchedulesOtherMarkers:count(x=>x.phase.sourceScheduleInstalled!==false),priorYearQ:count(x=>x.phase.crossYearQ),
  phaseSourceDisagreements:count(x=>x.phase.crossPhaseConflict),multiWeekMain:count(x=>x.phase.multiWeekMain),plannedObservedQSeparate:count(x=>x.phase.plannedObservedSeparate),
  draftOnly:count(x=>x.state==="review-draft-only")}};
}
function selfTestPilot(){
 let n=0;const check=(v,name)=>{if(!v)throw Error("Synthetic assertion "+name);n++};
 check(relation(null,null)==="unresolved","unknown not equal");
 check(relation(null,0)==="unresolved","unknown not zero");
 check(relation(0,0)==="same","explicit zeros equal");
 check(relation(0,1)==="different","known difference");
 check(tableEqual({a:3,b:1},{b:1,a:3}),"stage key order");
 check(!tableEqual({a:0},{}),"missing stage not zero");
 check(!tableEqual(null,{}),"null table not empty");
 let fail=false;try{one([{id:"a"},{id:"a"}],x=>x.id==="a","synthetic")}catch{fail=true}check(fail,"duplicate join");
 fail=false;try{one([],()=>true,"synthetic")}catch{fail=true}check(fail,"missing join");
 fail=false;try{unique([{id:"a"},{id:"a"}],"id")}catch{fail=true}check(fail,"duplicate identity");
 const phase={crossYearQ:true,crossPhaseConflict:true,multiWeekMain:true,plannedObservedSeparate:true};
 const f=flagsFor({status:"ko",qSeedAligned:false,wcQ:2,wcMain:null},{status:"ko",flags:{bye:1,wc:1,star:1}},{status:"different"},"?",phase);
 for(const k of ["entry-evidence-missing","Q-seeding-adaptation","Q-WC-reservation","conditional-Main-WC","rank-reference-adaptation","BYE-award-entitlement","WC-award-entitlement","award-note-unresolved","prestart-or-prior-season-Q","phase-source-disagreement","multiweek-stage-slots","planned-v-observed-Q","exact-edition-approval","source-rights","native-GenII-acceptance"])check(f.includes(k),k);
 const g=flagsFor({status:"group"},{status:"group",flags:{}},{status:"special"},"✓",{});
 check(g.includes("selection-and-eligibility-snapshot")&&!g.includes("Q-WC-reservation"),"group selection separate");
 check(g.includes("source-rights")&&g.includes("exact-edition-approval"),"nominal completeness not permission");
 const sample=[{id:"atp_2024_fixture",category:"synthetic"},{id:"atp_2025_fixture",category:"synthetic"}];
 const cross=sample.map(r=>"| [`"+r.id+"`] | synthetic | 2090-01-01 – 2090-01-07 |").join("\n");
 check(selectRows(cross,()=>sample,["fixture"]).length===2,"one explicit paired selection");
 for(const invalid of [[],["fixture","fixture"],["../fixture"],[null]]){let rejected=false;try{validateSelection(invalid)}catch{rejected=true}check(rejected,"invalid selection");}
 fail=false;try{selectRows(cross,()=>sample.slice(0,1),["fixture"])}catch{fail=true}check(fail,"missing year");
 fail=false;try{selectRows(cross,()=>[sample[0],sample[0]],["fixture"])}catch{fail=true}check(fail,"duplicate year");
 return n;
}
// NODE_CLI (not executed in connector-side V8)
import {parseCrosswalk,parseGeometryProfile,inspectGeometry} from "./universal_catalog_review.mjs";
import {inspectPoints} from "./universal_award_catalog_review.mjs";
import {parseProfile as parseEntryProfile,audit as auditEntry} from "./universal_entry_review.mjs";
const deps={parseCrosswalk,parseGeometryProfile,inspectGeometry,inspectPoints,parseEntryProfile,auditEntry};
if(process.argv[2]==="--self-test"){
 process.stdout.write(JSON.stringify({tests:selfTestPilot()})+"\n");
}else{
 if(![8,9].includes(process.argv.length))throw Error("Expected <crosswalk.md> <research-root> <installed-profiles.json> <phase2024.json> <phase2025.json> <GS-evidence-directory> [comma-separated-series]");
 const {readFile}=await import("node:fs/promises");
 const {join}=await import("node:path");
 const [,,crossPath,researchRoot,installedPath,phase24,phase25,gsDir,selectionArg]=process.argv;
 const selection=selectionArg===undefined?series:validateSelection(selectionArg.split(","));
 const readJson=async p=>JSON.parse(await readFile(p,"utf8"));
 const cross=await readFile(crossPath,"utf8"),rows=selectRows(cross,parseCrosswalk,selection);
 const profiles=await Promise.all(rows.map(async r=>({id:r.id,source:await readFile(join(researchRoot,"docs",r.path),"utf8")})));
 const installed=(await readJson(installedPath)).profiles;
 const phaseFiles=await Promise.all([phase24,phase25].map(readJson));
 const [gsCalendar,gsDraw,gsRules]=await Promise.all(["calendar_evidence_v1.json","draw_evidence_v1.json","modern_rules_evidence_v1.json"].map(p=>readJson(join(gsDir,p))));
 const report=buildReview({cross,profiles,installed,phaseFiles,gsCalendar,gsDraw,gsRules,selection},deps);
 process.stdout.write(JSON.stringify({report,tests:selfTestPilot()},null,2)+"\n");
}
