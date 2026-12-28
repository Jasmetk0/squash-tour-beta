// Package-level evidence routing only. The existing Python ATP W52 mapper,
// Run preview and qualification projection own their respective contracts.
// This module never selects a Run week, round, match, slot or points closure.
const FIRST=2000,LAST=2026,SELECTED=[2000,2001];
const ATP_KIND="tennis.calendar.occurrence.reference.v1";
const PROVISIONAL="provisional_published_schedule";
const SPECIAL="verified_atp_results_archive_with_separate_finals_historical_window";
const ATP_STATUS=["verified_results_archive",SPECIAL,PROVISIONAL];
const PRIORITY=["outside-civil-source-year","three-source-iso-weeks","source-iso-w53",
  "separate-finals-window-source","provisional-atp-schedule","slam-main-unreviewed",
  "slam-offset37-source-window-split","slam-alternate-actual-final",
  "slam-original-published-q-window","slam-q-main-shared-iso-week"];
const GATES=["source-rights","exact-template-version-and-edition-list-approval",
  "historical-format-and-match-adaptation","explicit-main-and-qualification-slot-plan",
  "entry-seeding-reservation-and-replacement","dated-awards-ranking-and-race",
  "immutable-package-compiler-and-admin-import","actual-edition-play-and-history",
  "save-reopen-replay-and-ranking-publication"];
const requireReview=(ok,reason)=>{if(!ok)throw Error("W52 reference review: "+reason);};
const hex=s=>typeof s==="string"&&/^[0-9a-f]{64}$/.test(s);
const validId=s=>typeof s==="string"&&/^[a-z0-9_]+$/.test(s);
const ordered=(a,b)=>a<b?-1:a>b?1:0;
const inScope=y=>Number.isSafeInteger(y)&&y>=FIRST&&y<=LAST;
const sameSet=(a,b)=>a.size===b.size&&[...a].every(x=>b.has(x));
const distinctIds=(rows,label)=>{
  requireReview(Array.isArray(rows)&&rows.every(validId)&&new Set(rows).size===rows.length,label);
  return new Set(rows);
};
const weekDay=day=>((day+3)%7+7)%7+1;
function sourceIso(day){
  const thursday=day+4-weekDay(day),y=new Date(thursday*86400000).getUTCFullYear();
  return {year:y,week:Math.floor((thursday-Date.UTC(y,0,1)/86400000)/7)+1};
}
function sourceInterval(start,end,weeks,year,publishedDay){
  const a=publishedDay(start),b=publishedDay(end);
  requireReview(a<=b&&Number.isSafeInteger(a)&&Number.isSafeInteger(b),"source interval");
  const startMonday=a-weekDay(a)+1,endMonday=b-weekDay(b)+1;
  requireReview(Array.isArray(weeks)&&weeks.length===(endMonday-startMonday)/7+1&&
    weeks.every((v,i)=>{const expected=sourceIso(startMonday+i*7);return v.year===expected.year&&v.week===expected.week;}),"source ISO labels");
  const flags=[];
  if(Number(start.slice(0,4))!==year||Number(end.slice(0,4))!==year)flags.push("outside-civil-source-year");
  if(weeks[0].year!==weeks.at(-1).year)flags.push("cross-source-iso-year");
  if(weeks.length===3)flags.push("three-source-iso-weeks");
  if(weeks.some(w=>w.week===53))flags.push("source-iso-w53");
  if(weekDay(b)<=5)flags.push("source-non-weekend-finish");
  return {flags,first:a,last:b,week_count:weeks.length};
}
function slamWindow(window,year,publishedDay){
  requireReview(window&&Array.isArray(window.iso_weeks)&&window.run_offsets,"Slam window");
  const interval=sourceInterval(window.start,window.end,window.iso_weeks,year,publishedDay);
  const split={};
  // The stored source label projection is not a Run-calendar binding. Validate
  // its shape and distinguish splits; do not generate or install a clock.
  for(const label of ["1","37"]){
    const rows=window.run_offsets[label];
    requireReview(Array.isArray(rows)&&rows.length===interval.week_count&&rows.every(r=>
      Number.isSafeInteger(r.season_start_year)&&Number.isSafeInteger(r.season_week)&&r.season_week>=1&&r.season_week<=52),
      "Slam source offset labels");
    split[label]=new Set(rows.map(r=>r.season_start_year)).size>1?1:0;
  }
  return {...interval,split};
}
function summary(rows){
  const counts={};
  for(const r of rows)for(const f of r.flags)counts[f]=(counts[f]??0)+1;
  const count=fn=>rows.filter(fn).length;
  return {candidates:rows.length,atp:count(r=>r.source_kind==="atp-tour"),
    slams:count(r=>r.source_kind==="grand-slam"),priority:count(r=>r.priority==="specific-source-review"),
    atp_priority:count(r=>r.source_kind==="atp-tour"&&r.priority==="specific-source-review"),
    slam_priority:count(r=>r.source_kind==="grand-slam"&&r.priority==="specific-source-review"),
    flag_counts:Object.fromEntries(Object.entries(counts).sort((a,b)=>ordered(a[0],b[0]))),
    source_main_dated:count(r=>r.source_kind==="grand-slam"&&r.source_state==="played"),
    source_atp_dated:count(r=>r.source_kind==="atp-tour"),
    source_q_evidence:count(r=>r.qualification.state!=="not-supplied-by-this-source"),
    source_q_routes:Object.fromEntries(["observed_endpoints","schedule_and_closure","not-supplied-by-this-source"].map(k=>
      [k,count(r=>r.qualification.state===k)])),
    source_iso_week_spans:Object.fromEntries(["atp-tour","grand-slam"].map(k=>[k,Object.fromEntries([1,2,3].map(n=>
      [String(n),count(r=>r.source_kind===k&&r.source_week_count===n)]))])),
    approved_slot_plans:0,historical_edition_credit:0};
}
function rowState(row){
  return {...row,flags:[...row.flags].sort(ordered),
    priority:row.flags.some(f=>PRIORITY.includes(f))?"specific-source-review":"ordinary-explicit-slot-review",
    main_slot_plan:"unresolved",qualification_slot_plan:"unresolved-or-independently-not-applicable",
    sporting_schedule:"not-approved",historical_edition_credit:0};
}
function noQ(){return {state:"not-supplied-by-this-source",planned_slot_credit:0};}
export function buildW52ReferenceReview(report,atp,slam,atpSha,slamSha,sha256,fingerprint,publishedDay,selection){
  // The outer coverageReport plus parent-roster option verify both source text
  // hashes and the exact ATP/GS candidate and exclusion partitions. This
  // function rechecks source identities and never accepts a guessed schedule.
  requireReview(selection==="2000-2001"&&hex(atpSha)&&hex(slamSha)&&report.schema==="atp-coverage.v1"&&
    report.status==="REVIEW_ONLY"&&report.parent_roster_evidence?.calendar_source_sha256===atpSha&&
    report.parent_roster_overlay?.state==="ATP-partition-match","trusted source/scope context");
  const rows=[],byId=new Map(),seen=new Set(),excluded=distinctIds(report.not_held,"report exclusions");
  for(const row of report.editions){
    requireReview(validId(row.id)&&!byId.has(row.id)&&!excluded.has(row.id)&&inScope(row.year)&&validId(row.category),"report candidate");
    byId.set(row.id,row);
  }
  const add=r=>{const candidate=byId.get(r.id);
    requireReview(candidate&&candidate.year===r.year&&candidate.category===r.category&&!seen.has(r.id),"candidate/source join");
    seen.add(r.id);rows.push(rowState(r));};
  for(const e of atp.entities){
    const p=e.payload,y=p?.atp_season_year;
    if(e.entity_kind!==ATP_KIND||!inScope(y))continue;
    requireReview(e.valid===true&&e.entity_schema_version===1&&validId(p.series_id)&&
      e.source_entity_id==="atp_"+y+"_"+p.series_id&&ATP_STATUS.includes(p.year_source_state)&&
      (p.year_source_state===PROVISIONAL)===(y===LAST)&&p.run_week_projection==="not_applied_source_only"&&
      p.no_match_or_result_claim===true&&p.not_squash_rules===true,"ATP source identity/status");
    const weeks=p.iso_weeks_occupied.map(w=>({year:w.iso_year,week:w.iso_week}));
    const iv=sourceInterval(p.start_date,p.end_date,weeks,y,publishedDay);
    requireReview(p.duration_days_inclusive===iv.last-iv.first+1,"ATP source duration");
    const flags=[...iv.flags];
    if(p.year_source_state===PROVISIONAL)flags.push("provisional-atp-schedule");
    if(p.year_source_state===SPECIAL&&p.category_id==="atp_finals")flags.push("separate-finals-window-source");
    // All ATP dates here are event-source intervals, not a Main/Q assertion.
    add({id:e.source_entity_id,year:y,category:p.category_id,source_kind:"atp-tour",
      source_state:p.year_source_state,source_interval_kind:"published-event-window-not-main-q-split",
      source_week_count:iv.week_count,
      source_projection_sha256:fingerprint({id:e.source_entity_id,status:p.year_source_state,
        start:p.start_date,end:p.end_date,weeks},sha256),flags,qualification:noQ()});
  }
  requireReview(slam.schema_version==="grand_slam_source_evidence.v1"&&
    Array.isArray(slam.series)&&slam.series.length===4,"Slam source context");
  const series=distinctIds(slam.series.map(s=>s.series_id),"Slam series identities");
  const detailed=new Map();
  for(const e of slam.editions){
    if(!inScope(e.year))continue;
    requireReview(series.has(e.series_id)&&e.occurrence_id==="atp_"+e.year+"_"+e.series_id&&
      !detailed.has(e.occurrence_id),"Slam detailed identity");
    detailed.set(e.occurrence_id,e);
  }
  const foundByYear=new Map(),slamExcluded=[],detailedSeen=new Set();
  for(const e of slam.inventory){
    const y=e.year;
    if(!inScope(y))continue;
    const id=e.occurrence_id;
    requireReview(series.has(e.series_id)&&id==="atp_"+y+"_"+e.series_id,"Slam inventory identity");
    if(!foundByYear.has(y))foundByYear.set(y,new Set());
    requireReview(!foundByYear.get(y).has(e.series_id),"duplicate Slam membership");
    foundByYear.get(y).add(e.series_id);
    if(e.status==="cancelled"){
      requireReview(excluded.has(id)&&!e.main&&!detailed.has(id),"Slam cancelled scope");slamExcluded.push(id);continue;
    }
    const base={id,year:y,category:"grand_slam",source_kind:"grand-slam",source_state:e.status,
      qualification:noQ(),flags:[]};
    if(e.status==="unreviewed"){
      requireReview(!e.main&&!detailed.has(id)&&!e.actual_mens_final_evidence,"unreviewed Slam is not dated");
      add({...base,source_interval_kind:"no-reviewed-main-window",
        source_projection_sha256:fingerprint({id,status:e.status},sha256),flags:["slam-main-unreviewed"]});
      continue;
    }
    requireReview(e.status==="played"&&e.main,"Slam played source");
    const main=slamWindow(e.main,y,publishedDay),flags=[...main.flags];
    if(main.split["37"])flags.push("slam-offset37-source-window-split");
    if(main.split["1"])flags.push("slam-offset1-source-window-split");
    const alt=e.actual_mens_final_evidence;
    const evidence={main:e.main};
    if(alt){
      requireReview(typeof alt.date==="string"&&typeof alt.source==="string"&&alt.actual_window_projection,
        "alternate actual-final context");
      const alternative=slamWindow(alt.actual_window_projection,y,publishedDay);
      requireReview(alt.actual_window_projection.end===alt.date,"alternate actual-final endpoint");
      flags.push("slam-alternate-actual-final");
      if(alternative.week_count!==main.week_count)flags.push("slam-alternate-final-week-span-differs");
      if(alternative.split["37"]!==main.split["37"])flags.push("slam-alternate-final-offset37-split-differs");
      evidence.alternate_final={date:alt.date,window:alt.actual_window_projection};
    }
    let qualification=noQ();
    if(detailed.has(id)){
      const d=detailed.get(id);detailedSeen.add(id);
      requireReview(d.sporting_profile_status==="not_imported"&&d.schedule_status==="not_previewed"&&
        d.qualification&&["observed_endpoints","schedule_and_closure"].includes(d.qualification_evidence)&&
        fingerprint(d.main,sha256)===fingerprint(e.main,sha256),"Slam detailed source join");
      const q=slamWindow(d.qualification,y,publishedDay);
      requireReview(q.last<main.first,"Q/Main source order");
      const key=w=>w.year+":"+w.week;
      const mainWeeks=new Set(e.main.iso_weeks.map(key));
      if(d.qualification.iso_weeks.some(w=>mainWeeks.has(key(w))))flags.push("slam-q-main-shared-iso-week");
      if(Object.hasOwn(d,"original_published_qualification")){
        requireReview(Array.isArray(d.original_published_qualification)&&d.original_published_qualification.length===2&&
          d.original_published_qualification.every(v=>typeof v==="string"),"original Q evidence shape");
        const [originalStart,originalEnd]=d.original_published_qualification;
        requireReview(publishedDay(originalStart)<=publishedDay(originalEnd),"original Q evidence interval");
        flags.push("slam-original-published-q-window");
        if(originalStart!==d.qualification.start||originalEnd!==d.qualification.end)
          flags.push("slam-original-published-q-window-differs");
        evidence.original_published_qualification=d.original_published_qualification;
      }
      evidence.qualification=d.qualification;evidence.qualification_evidence=d.qualification_evidence;
      qualification={state:d.qualification_evidence,source_projection_sha256:fingerprint(d.qualification,sha256),
        source_week_count:q.week_count,planned_slot_credit:0};
    }
    add({...base,source_interval_kind:"reviewed-main-source-window",source_week_count:main.week_count,source_projection_sha256:fingerprint(evidence,sha256),
      flags,qualification});
  }
  for(let y=FIRST;y<=LAST;y++)requireReview(foundByYear.get(y)?.size===4,"incomplete Slam inventory year");
  requireReview(detailedSeen.size===detailed.size&&seen.size===byId.size,"source/candidate partition");
  const parentExcluded=distinctIds(report.parent_roster_evidence.explicit_exclusions.map(e=>e.edition_id),"ATP excluded evidence");
  requireReview(sameSet(excluded,new Set([...parentExcluded,...slamExcluded]))&&
    excluded.size===parentExcluded.size+slamExcluded.length,"exact exclusion union");
  rows.sort((a,b)=>a.year-b.year||ordered(a.id,b.id));
  const selected=rows.filter(r=>SELECTED.includes(r.year));
  const roster=selected.map(r=>({id:r.id,year:r.year,category:r.category}));
  requireReview(selected.length===138&&selected.filter(r=>r.source_kind==="grand-slam").length===8&&
    SELECTED.every(y=>selected.filter(r=>r.year===y).length===69&&
      selected.filter(r=>r.year===y&&r.category==="atp_finals").length===1&&
      selected.filter(r=>r.year===y&&r.source_kind==="grand-slam"&&r.source_state==="played").length===4),
    "reference milestone membership");
  const scenario={schema:"atp-w52-reference-plan.v1",source_years:SELECTED,
    status:"BLOCKED",roster_sha256:fingerprint(roster,sha256),
    proposed_test_clock:{weeks_per_year:52,run_start_year:2000,run_seasons:3,run_offset:1,
      completed_weeks_target:104,opened_absolute_week_target:105,opened_season_target:3,opened_season_week_target:1},
    scope:summary(selected),required_gates:GATES,rows:selected,
    stages:[
      {id:"immutable-source-and-approved-package-plan",state:"blocked-no-receipt"},
      {id:"actual-admin-import-explicit-save-s1w1",state:"blocked-no-receipt"},
      {id:"s1w52-complete-save-s2w1-shutdown-cold-reopen",state:"blocked-no-receipt"},
      {id:"s2w52-complete-open-s3w1",state:"blocked-no-receipt"},
      {id:"complete-edition-match-rally-ranking-history-and-root-replay-check",state:"blocked-no-receipt"}
    ],
    evidence_requirements:["same-candidate-and-saved-lineage","exact-roster-all-eight-slams-no-implicit-skips",
      "approved-explicit-calendar-slots-and-actual-play","unique-match-rally-results-and-q-main-transfer",
      "actual-entry-replacement-bye-withdrawal-and-historical-awards",
      "immutable-saved-package-revision-clock-and-ranking-publication",
      "cold-reopen-and-root-replay-match-result-ranking-history-integrity"],
    runtime_result:"not-executed",historical_edition_credit:0};
  return {schema:"w52-reference-review.v1",status:"REVIEW_ONLY",private_output:"required",
    atp_calendar_sha256:atpSha,slam_source_sha256:slamSha,
    parent_roster_evidence_sha256:fingerprint(report.parent_roster_evidence,sha256),
    source_candidate_roster_sha256:fingerprint(rows.map(r=>({id:r.id,year:r.year,category:r.category})),sha256),
    seasons:Array.from({length:LAST-FIRST+1},(_,i)=>({year:FIRST+i,...summary(rows.filter(r=>r.year===FIRST+i))})),
    summary:summary(rows),explicit_exclusions:excluded.size,
    priority_routes:rows.filter(r=>r.priority==="specific-source-review"),
    other_flag_routes:rows.filter(r=>r.priority!=="specific-source-review"&&r.flags.length>0),
    source_qualification_routes:rows.filter(r=>r.qualification.state!=="not-supplied-by-this-source"),scenario,
    source_projection_is_not_run_slot_mapping:"required-existing-clock-and-explicit-sporting-plan",
    historical_edition_credit:0,run_slot_credit:0,runtime_acceptance_credit:0};
}

export function runW52ReferenceReviewTests(sha256,fingerprint,publishedDay){
  const tests=[];
  const check=(name,fn)=>{try{
    if(fn()!==true)throw Error("assertion failed");
    tests.push({name:"W52 reference review: "+name,pass:true});
  }catch(e){tests.push({name:"W52 reference review: "+name,pass:false,error:String(e)});}};
  const reject=(name,fn,reason)=>check(name,()=>{try{fn();}catch(e){return String(e).includes(reason);}return false;});
  function fixture(){
    const atp={entities:[]},slam={schema_version:"grand_slam_source_evidence.v1",
      series:Array.from({length:4},(_,i)=>({series_id:"slam_test_"+i})),inventory:[],editions:[]};
    const report={schema:"atp-coverage.v1",status:"REVIEW_ONLY",editions:[],not_held:[],
      parent_roster_evidence:{calendar_source_sha256:sha256("ATP"),explicit_exclusions:[]},
      parent_roster_overlay:{state:"ATP-partition-match"}};
    const toWindow=(start,end)=>{
      const a=publishedDay(start),b=publishedDay(end),m=a-weekDay(a)+1,last=b-weekDay(b)+1;
      const iso_weeks=Array.from({length:(last-m)/7+1},(_,i)=>sourceIso(m+i*7));
      return {start,end,iso_weeks,run_offsets:Object.fromEntries([1,37].map(o=>[String(o),iso_weeks.map(w=>({
        season_start_year:w.week>=o?w.year:w.year-1,season_week:(w.week-o+52)%52+1
      }))]))};
    };
    for(let y=FIRST;y<=LAST;y++){
      const n=SELECTED.includes(y)?65:1;
      for(let i=0;i<n;i++){
        const series_id="test_atp_"+i,category_id=i===0?"atp_finals":"atp_250",id="atp_"+y+"_"+series_id;
        const w=toWindow(y+"-01-03",y+"-01-09");
        atp.entities.push({entity_kind:ATP_KIND,entity_schema_version:1,valid:true,source_entity_id:id,
          payload:{atp_season_year:y,series_id,category_id,year_source_state:y===2026?PROVISIONAL:y===2003?SPECIAL:ATP_STATUS[0],
            start_date:w.start,end_date:w.end,iso_weeks_occupied:w.iso_weeks.map(v=>({iso_year:v.year,iso_week:v.week})),
            duration_days_inclusive:7,no_match_or_result_claim:true,not_squash_rules:true,run_week_projection:"not_applied_source_only"}});
        report.editions.push({id,year:y,category:category_id});
      }
      for(const s of slam.series){
        const id="atp_"+y+"_"+s.series_id;
        const status=y===2026?"unreviewed":y===2020&&s.series_id==="slam_test_0"?"cancelled":"played";
        const e={year:y,series_id:s.series_id,occurrence_id:id,status};
        if(status==="played")e.main=toWindow(y+"-06-05",y+"-06-18");
        slam.inventory.push(e);
        if(status==="cancelled")report.not_held.push(id);else report.editions.push({id,year:y,category:"grand_slam"});
      }
    }
    const e=slam.inventory.find(x=>x.year===2024);
    const q=toWindow("2024-06-02","2024-06-04");
    slam.editions.push({year:e.year,series_id:e.series_id,occurrence_id:e.occurrence_id,main:e.main,
      qualification:q,qualification_evidence:"observed_endpoints",sporting_profile_status:"not_imported",schedule_status:"not_previewed"});
    return {report,atp,slam,toWindow};
  }
  const run=(change=()=>{},selection="2000-2001")=>{
    const f=fixture();change(f);
    return buildW52ReferenceReview(f.report,f.atp,f.slam,sha256("ATP"),sha256("GS"),sha256,fingerprint,publishedDay,selection);
  };
  check("blocked exact 138-candidate and eight-Slam reference",()=>{const r=run();return r.scenario.scope.candidates===138&&
    r.scenario.scope.slams===8&&r.scenario.status==="BLOCKED"&&r.scenario.rows.every(x=>x.main_slot_plan==="unresolved")&&
    r.runtime_acceptance_credit===0;});
  check("explicit three-season test horizon and target W105",()=>{const c=run().scenario.proposed_test_clock;
    return c.weeks_per_year===52&&c.run_seasons===3&&c.run_offset===1&&c.opened_absolute_week_target===105;});
  check("no fake stage receipts",()=>run().scenario.stages.every(s=>s.state==="blocked-no-receipt"));
  check("provisional ATP vs unreviewed Slam distinct",()=>{const r=run();return r.summary.flag_counts["provisional-atp-schedule"]===1&&
    r.summary.flag_counts["slam-main-unreviewed"]===4;});
  check("civil/source ISO labels only",()=>{const r=run();return r.run_slot_credit===0&&
    r.scenario.rows.filter(x=>x.source_kind==="atp-tour").every(x=>x.source_interval_kind==="published-event-window-not-main-q-split");});
  check("Q source evidence never gives planned credit",()=>{const r=run();return r.summary.source_q_evidence===1&&
    r.scenario.rows.every(r=>r.qualification.planned_slot_credit===0);});
  check("alternate actual-final route separate",()=>{const r=run(f=>{const e=f.slam.inventory.find(x=>x.year===2000);
    e.actual_mens_final_evidence={date:"2000-06-19",source:"synthetic",actual_window_projection:f.toWindow("2000-06-05","2000-06-19")};});
    return r.summary.flag_counts["slam-alternate-actual-final"]===1;});
  check("original published Q separate",()=>{const r=run(f=>f.slam.editions[0].original_published_qualification=["2024-06-01","2024-06-04"]);
    return r.summary.flag_counts["slam-original-published-q-window"]===1&&
      r.summary.flag_counts["slam-original-published-q-window-differs"]===1&&r.source_qualification_routes.length===1;});
  check("Slam offset37 split is a source route, not a Run slot",()=>{const r=run(f=>{
    const e=f.slam.inventory.find(x=>x.year===2000);e.main=f.toWindow("2000-09-04","2000-09-17");});
    return r.summary.flag_counts["slam-offset37-source-window-split"]===1&&r.run_slot_credit===0;});
  check("source W53 remains a priority without conversion",()=>{const r=run(f=>{
    const p=f.atp.entities.find(x=>x.payload.atp_season_year===2010).payload,w=f.toWindow("2010-01-03","2010-01-10");
    p.start_date=w.start;p.end_date=w.end;p.duration_days_inclusive=8;
    p.iso_weeks_occupied=w.iso_weeks.map(v=>({iso_year:v.year,iso_week:v.week}));});
    return r.priority_routes.some(x=>x.id==="atp_2010_test_atp_0"&&x.flags.includes("source-iso-w53"))&&r.run_slot_credit===0;});
  check("all flagged rows retained without priority inflation",()=>{const r=run();return r.other_flag_routes.every(x=>x.priority==="ordinary-explicit-slot-review"&&x.flags.length>0)&&
    r.priority_routes.length===r.summary.priority;});
  check("row order invariant",()=>fingerprint(run(),sha256)===fingerprint(run(f=>{
    f.report.editions.reverse();f.atp.entities.reverse();f.slam.inventory.reverse();}),sha256));
  reject("wrong scenario",()=>run(()=>{},"2001-2002"),"trusted source/scope context");
  reject("no verified parent overlay",()=>run(f=>delete f.report.parent_roster_overlay),"trusted source/scope context");
  reject("extra report key",()=>run(f=>f.report.editions.push({id:"unmatched",year:2000,category:"atp_250"})),"source/candidate partition");
  reject("wrong category",()=>run(f=>f.report.editions[0].category="grand_slam"),"candidate/source join");
  reject("duplicate candidate",()=>run(f=>f.report.editions.push(f.report.editions[0])),"report candidate");
  reject("missing required Slam",()=>run(f=>{const e=f.slam.inventory.find(x=>x.year===2000);
    f.slam.inventory=f.slam.inventory.filter(x=>x!==e);f.report.editions=f.report.editions.filter(x=>x.id!==e.occurrence_id);}),"incomplete Slam inventory year");
  reject("cancelled Slam cannot be candidate",()=>run(f=>{const e=f.slam.inventory.find(x=>x.status==="cancelled");
    f.report.editions.push({id:e.occurrence_id,year:e.year,category:"grand_slam"});}),"report candidate");
  reject("wrong exclusion set",()=>run(f=>f.report.not_held.push("invented")),"exact exclusion union");
  reject("wrong ATP ISO label",()=>run(f=>f.atp.entities[0].payload.iso_weeks_occupied[0].iso_week=99),"source ISO labels");
  reject("ATP 2026 final masquerade",()=>run(f=>f.atp.entities.at(-1).payload.year_source_state=ATP_STATUS[0]),"ATP source identity/status");
  reject("unreviewed Slam cannot have invented dates",()=>run(f=>f.slam.inventory.at(-1).main=f.toWindow("2026-06-05","2026-06-18")),"unreviewed Slam is not dated");
  reject("Q/Main date inversion",()=>run(f=>f.slam.editions[0].qualification=f.toWindow("2024-06-18","2024-06-19")),"Q/Main source order");
  reject("wrong detailed Main join",()=>run(f=>f.slam.editions[0].main=f.toWindow("2024-06-06","2024-06-18")),"Slam detailed source join");
  reject("invalid source offset label",()=>run(f=>f.slam.inventory[0].main.run_offsets["37"][0].season_week=53),"Slam source offset labels");
  return {passed:tests.filter(t=>t.pass).length,total:tests.length,tests};
}
