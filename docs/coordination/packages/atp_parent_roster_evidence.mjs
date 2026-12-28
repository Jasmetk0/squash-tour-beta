// Optional, private reconciliation of two exact ATP source snapshots. This is
// not an exhaustive historic census, a Run calendar, or sporting approval.
const FIRST=2000,LAST=2026,PARENT_FIRST=1990;
const OLD="tennis_masters_and_international_series",MODERN="atp_masters_1000_500_250";
const OLD_TIERS=["atp_international_series","atp_international_series_gold","tennis_masters_series"];
const MODERN_TIERS=["atp_250","atp_500","atp_masters_1000"];
const COVERAGE="tennis.calendar.coverage.reference.v1",OCCURRENCE="tennis.calendar.occurrence.reference.v1";
const STATUS={
  verified_results_archive:"verified_complete_known_series_dates",
  verified_atp_results_archive_with_separate_finals_historical_window:"verified_complete_archive_dates_with_alternate_finals_window",
  provisional_published_schedule:"provisional_complete_named_schedule"
};
const PROVISIONAL="provisional_published_schedule";
const STATES=["dated","explicit-not-held","absent-unverified"];
const MATRIX_KEYS=STATES.flatMap(a=>STATES.map(b=>a+"->"+b)).filter(x=>x!=="absent-unverified->absent-unverified");
const hex=s=>typeof s==="string"&&/^[0-9a-f]{64}$/.test(s);
const validId=s=>typeof s==="string"&&/^[a-z0-9_]+$/.test(s);
const ensure=(ok,reason)=>{if(!ok)throw Error("ATP parent roster evidence: "+reason);};
const ordered=(a,b)=>a<b?-1:a>b?1:0;
const uniqueIdSet=(rows,label)=>{
  ensure(Array.isArray(rows)&&rows.every(validId)&&new Set(rows).size===rows.length,label);
  return new Set(rows);
};
const sameSet=(a,b)=>a.size===b.size&&[...a].every(x=>b.has(x));
const sameObject=(a,b)=>JSON.stringify(Object.entries(a).sort((a,b)=>ordered(a[0],b[0])))===
  JSON.stringify(Object.entries(b).sort((a,b)=>ordered(a[0],b[0])));
const plain=o=>o&&typeof o==="object"&&!Array.isArray(o);
const eraOf=y=>y<=2008?OLD:MODERN;
const tiersOf=y=>y<=2008?OLD_TIERS:MODERN_TIERS;
const yearOfDay=day=>new Date(day*86400000).getUTCFullYear();
function weekday(day){return ((day+3)%7+7)%7+1;} // Monday=1, epoch day 0=Thursday
function isoWeek(day){
  const thursday=day+4-weekday(day),year=yearOfDay(thursday);
  const jan1=Date.UTC(year,0,1)/86400000;
  return {iso_week:Math.floor((thursday-jan1)/7)+1,iso_year:year};
}
function weekMatches(value,expected){
  return plain(value)&&Object.keys(value).length===2&&value.iso_week===expected.iso_week&&value.iso_year===expected.iso_year;
}
function intervalEvidence(p,publishedDay){
  const first=publishedDay(p.start_date),last=publishedDay(p.end_date);
  ensure(Number.isSafeInteger(first)&&Number.isSafeInteger(last)&&first<=last&&
    p.duration_days_inclusive===last-first+1&&p.start_calendar_year===yearOfDay(first),"date duration/start year");
  const startMonday=first-weekday(first)+1,endMonday=last-weekday(last)+1;
  const n=(endMonday-startMonday)/7+1;
  ensure(Array.isArray(p.iso_weeks_occupied)&&p.iso_weeks_occupied.length===n&&
    weekMatches(p.start_year_week,isoWeek(first))&&weekMatches(p.end_year_week,isoWeek(last))&&
    p.iso_weeks_occupied.every((w,i)=>weekMatches(w,isoWeek(startMonday+7*i))),"ISO week projection");
  return {iso_weeks:n,outside_label_year:yearOfDay(first)!==p.atp_season_year||
    yearOfDay(last)!==p.atp_season_year?1:0,week53:p.iso_weeks_occupied.some(w=>w.iso_week===53)?1:0};
}
function sourceReferences(e,p,parent){
  ensure(Array.isArray(e.references)&&e.references.length===2,"occurrence references");
  for(const [kind,id,packageId] of [
    ["tennis.category.reference.v1",p.category_id,parent.category_source_package_id],
    ["tennis.series.reference.v1",p.series_id,parent.series_source_package_id]]) {
    ensure(e.references.filter(r=>r.expected_entity_kind===kind&&r.minimum_schema_version===1&&
      r.source_entity_id===id&&r.source_package_id===packageId).length===1,"occurrence reference identity");
  }
}
function sourceSeason(parent,y){
  ensure(parent.year===y&&parent.era===eraOf(y)&&
    parent.edition_assertion==="none; reference membership does not prove played annual edition"&&
    parent.source_coverage==="partial_historical_reference_not_complete_atp_tour_census","parent season context");
  const categories=uniqueIdSet(parent.category_ids,"parent category list");
  const allowed=new Set([...tiersOf(y),"atp_finals",...(y>=2009?["next_gen_finals"]:[])]);
  ensure(plain(parent.series_category_ids)&&Object.keys(parent.series_category_ids).length>0,"parent membership");
  const members=new Map(Object.entries(parent.series_category_ids).sort((a,b)=>ordered(a[0],b[0])));
  ensure([...members].every(([id,c])=>validId(id)&&validId(c)&&allowed.has(c))&&
    sameSet(categories,new Set(members.values())),"parent category partition");
  const notHeld=uniqueIdSet(parent.known_not_held_series_ids,"parent known-not-held list");
  ensure([...notHeld].every(id=>members.has(id)),"parent cancelled outside membership");
  return {members,notHeld};
}
function allCounts(rows){
  const counts=new Map();
  for(const r of rows){
    if(!counts.has(r.category))counts.set(r.category,{memberships:0,dated:0,explicit_not_held:0,provisional_dated:0});
    const v=counts.get(r.category);v.memberships++;
    if(r.state==="dated"){v.dated++;if(r.source_status===PROVISIONAL)v.provisional_dated++;}
    else v.explicit_not_held++;
  }
  return Object.fromEntries([...counts].sort((a,b)=>ordered(a[0],b[0])));
}
function emptyMatrix(){return Object.fromEntries(MATRIX_KEYS.map(k=>[k,0]));}
function statePair(a,b){return (a?.state??"absent-unverified")+"->"+(b?.state??"absent-unverified");}
function countDates(rows){
  const dated=rows.filter(r=>r.state==="dated");
  const bins=new Map();
  for(const r of dated)bins.set(r.date_evidence.iso_weeks,(bins.get(r.date_evidence.iso_weeks)??0)+1);
  return {dated:dated.length,explicit_not_held:rows.length-dated.length,
    provisional_dated:dated.filter(r=>r.source_status===PROVISIONAL).length,
    iso_week_span_counts:Object.fromEntries([...bins].sort((a,b)=>a[0]-b[0])),
    outside_label_year:dated.reduce((n,r)=>n+r.date_evidence.outside_label_year,0),
    touches_iso_week53:dated.reduce((n,r)=>n+r.date_evidence.week53,0)};
}
function tierEvidence(season,rows){
  const v=season.played_tier_roster_validation,y=season.year;
  ensure(plain(v)&&v.not_an_edition_calendar===true,"parent tier validation context");
  if(y===LAST){
    ensure(v.status==="provisional_calendar_not_final_results"&&v.played_counts===null,"provisional tier counts unavailable");
    return "provisional-counts-unavailable";
  }
  ensure(v.status==="played_tour_tiers_reconciled_to_atp_results_archive"&&plain(v.played_counts),
    "parent tier status");
  const expected=Object.fromEntries(tiersOf(y).map(c=>[c,rows.filter(r=>r.category===c&&r.state==="dated").length]));
  ensure(sameObject(expected,v.played_counts),"parent tier count mismatch");
  return "source-tier-counts-match-not-independent-results-verification";
}

// Caller supplies trusted immutable normalized text pins; the module checks
// bytes of BOTH inputs before parsing. Resealing fixtures is only for tests.
export function auditAtpParentRoster(parentText,calendarText,expectedParentSha,expectedCalendarSha,
  sha256,fingerprint,parseReviewJson,publishedDay){
  ensure(hex(expectedParentSha)&&hex(expectedCalendarSha)&&typeof parentText==="string"&&
    typeof calendarText==="string"&&!parentText.includes("\r")&&!calendarText.includes("\r")&&
    sha256(parentText)===expectedParentSha&&sha256(calendarText)===expectedCalendarSha,"source identity");
  const parent=parseReviewJson(parentText),calendar=parseReviewJson(calendarText);
  ensure(parent.schema_version==="tennis.atp_tour_reference_seasons.v1"&&
    parent.from_year===PARENT_FIRST&&parent.to_year===LAST&&parent.seasons_count===LAST-PARENT_FIRST+1&&
    parent.category_source_package_id==="atp_tour_1990_2026_category"&&
    parent.series_source_package_id==="atp_tour_1990_2026_series"&&
    parent.historical_absence_semantics==="Missing means unverified, NOT nonexistent or cancelled"&&
    Array.isArray(parent.seasons)&&parent.seasons.length===parent.seasons_count,"parent schema/scope");
  ensure(calendar.schema_version===1&&calendar.source_version===1&&calendar.package_type==="Calendar"&&
    calendar.package_id==="atp_tour_1990_2026_calendar"&&Array.isArray(calendar.entities),"calendar schema/scope");
  const parentByYear=new Map(),coverageByYear=new Map(),datedByYear=new Map();
  for(const season of parent.seasons){
    const y=season.year;
    ensure(Number.isSafeInteger(y)&&y>=PARENT_FIRST&&y<=LAST&&!parentByYear.has(y),"duplicate/invalid parent season");
    parentByYear.set(y,season);
  }
  for(const e of calendar.entities){
    const p=e.payload,y=p?.atp_season_year;
    ensure(Number.isSafeInteger(y)&&y>=PARENT_FIRST&&y<=LAST,"calendar source year");
    if(y<FIRST)continue;
    ensure(e.entity_schema_version===1&&e.valid===true,"calendar entity context");
    if(e.entity_kind===COVERAGE){
      ensure(e.source_entity_id==="season_"+y+"_date_coverage"&&!coverageByYear.has(y)&&
        Array.isArray(e.references)&&e.references.length===0,"coverage identity");
      coverageByYear.set(y,p);
    }else if(e.entity_kind===OCCURRENCE){
      ensure(validId(p.series_id)&&validId(p.category_id)&&e.source_entity_id==="atp_"+y+"_"+p.series_id,
        "occurrence identity");
      if(!datedByYear.has(y))datedByYear.set(y,new Map());
      const map=datedByYear.get(y);
      ensure(!map.has(p.series_id),"duplicate dated membership");
      sourceReferences(e,p,parent);
      ensure(p.no_match_or_result_claim===true&&p.not_squash_rules===true&&
        p.run_week_projection==="not_applied_source_only","calendar source-only context");
      map.set(p.series_id,p);
    }else ensure(false,"unexpected calendar kind");
  }
  const years=new Map(),series=new Map(),seasons=[];
  for(let y=FIRST;y<=LAST;y++){
    const s=parentByYear.get(y),c=coverageByYear.get(y),dated=datedByYear.get(y);
    ensure(s&&c&&dated,"missing parent/coverage/dated season");
    const {members,notHeld}=sourceSeason(s,y);
    const coverageNotHeld=uniqueIdSet(c.known_not_held_series_ids,"calendar known-not-held list");
    const undated=uniqueIdSet(c.undated_series_ids,"calendar undated list");
    ensure(undated.size===0,"undated coverage unresolved");
    ensure(sameSet(notHeld,coverageNotHeld),"parent/calendar cancellation mismatch");
    ensure(Object.hasOwn(STATUS,c.year_source_status)&&STATUS[c.year_source_status]===c.date_coverage_state&&
      (y===LAST)===(c.year_source_status===PROVISIONAL)&&c.no_fabricated_dates===true&&
      c.not_squash_rules===true,"coverage/source state");
    ensure(c.roster_series_count===members.size&&c.dated_series_count===dated.size&&
      members.size===dated.size+notHeld.size,"coverage count mismatch");
    for(const [id,p] of dated){
      ensure(!notHeld.has(id),"dated/not-held overlap");
      ensure(members.has(id)&&members.get(id)===p.category_id,"parent/calendar category or membership mismatch");
      ensure(p.year_source_state===c.year_source_status,"occurrence/coverage status mismatch");
    }
    const rows=[...members].map(([id,category])=>{
      const p=dated.get(id),state=notHeld.has(id)?"explicit-not-held":"dated";
      ensure((state==="dated")===dated.has(id),"missing dated membership");
      const row={edition_id:"atp_"+y+"_"+id,series_id:id,year:y,era:s.era,category,state,
        source_status:c.year_source_status,calendar_reference_id:state==="dated"?"atp_"+y+"_"+id:"season_"+y+"_date_coverage"};
      if(p)row.date_evidence=intervalEvidence(p,publishedDay);
      if(!series.has(id))series.set(id,[]);
      series.get(id).push(row);
      return row;
    });
    const map=new Map(rows.map(r=>[r.series_id,r]));
    years.set(y,map);
    seasons.push({year:y,era:s.era,source_status:c.year_source_status,memberships:rows.length,
      member_projection_sha256:fingerprint(rows,sha256),
      dated_candidate_sha256:fingerprint(rows.filter(r=>r.state==="dated").map(r=>({id:r.edition_id,category:r.category})),sha256),
      ...countDates(rows),
      categories:allCounts(rows),tier_evidence:tierEvidence(s,rows)});
  }
  const chronological=[],changes=[],blocked=[],matrix=emptyMatrix();
  for(let y=FIRST;y<LAST;y++){
    const a=years.get(y),b=years.get(y+1),local=emptyMatrix();
    for(const id of new Set([...a.keys(),...b.keys()])){
      const k=statePair(a.get(id),b.get(id));
      local[k]++;matrix[k]++;
    }
    chronological.push({from_year:y,to_year:y+1,pairs:Object.values(local).reduce((n,v)=>n+v,0),states:local});
  }
  const observed={pairs:0,nonconsecutive_gap:0,consecutive:0,explicit_not_held_boundary:0,dated_to_dated:0,
    unchanged_category:0,changed_category:0,cross_era_dated:0,cross_era_changed:0,
    within_era_dated:0,within_era_changed:0,provisional_dated_pairs:0};
  const seenChanged=new Set();
  const endpoint=r=>({edition_id:r.edition_id,year:r.year,era:r.era,category:r.category,
    state:r.state,source_status:r.source_status,projection_sha256:fingerprint(r,sha256)});
  for(const id of [...series.keys()].sort(ordered)){
    const row=series.get(id);
    for(let i=1;i<row.length;i++){
      const a=row[i-1],b=row[i];observed.pairs++;
      if(b.year!==a.year+1){
        observed.nonconsecutive_gap++;
        blocked.push({series_id:id,from:endpoint(a),to:endpoint(b),state:"source-gap-unverified",
          missing_year_count:b.year-a.year-1});
        continue;
      }
      observed.consecutive++;
      if(a.state!=="dated"||b.state!=="dated"){
        observed.explicit_not_held_boundary++;
        blocked.push({series_id:id,from:endpoint(a),to:endpoint(b),state:"explicit-not-held-boundary"});
        continue;
      }
      observed.dated_to_dated++;
      if(b.source_status===PROVISIONAL||a.source_status===PROVISIONAL)observed.provisional_dated_pairs++;
      const cross=a.era!==b.era;
      observed[cross?"cross_era_dated":"within_era_dated"]++;
      if(a.category===b.category){observed.unchanged_category++;continue;}
      observed.changed_category++;observed[cross?"cross_era_changed":"within_era_changed"]++;
      seenChanged.add(id);
      changes.push({series_id:id,from:endpoint(a),to:endpoint(b),state:cross?"cross-era-category-review":"within-era-category-review",
        approval_credit:0});
    }
  }
  ensure(matrix["dated->dated"]===observed.dated_to_dated&&
    matrix["dated->explicit-not-held"]+matrix["explicit-not-held->dated"]+
    matrix["explicit-not-held->explicit-not-held"]===observed.explicit_not_held_boundary,
    "chronology partition");
  const all=[...years.values()].flatMap(m=>[...m.values()]);
  const exclusions=all.filter(r=>r.state==="explicit-not-held").map(r=>({
    edition_id:r.edition_id,year:r.year,category:r.category,series_id:r.series_id,era:r.era,
    state:r.state,coverage_reference_id:r.calendar_reference_id,source_status:r.source_status,
    projection_sha256:fingerprint(r,sha256)}));
  return {schema:"atp-parent-roster-evidence.v1",status:"REVIEW_ONLY",private_output:"required",
    scope:"ATP-only-source-label-years-2000-2026",parent_source_sha256:expectedParentSha,
    calendar_source_sha256:expectedCalendarSha,seasons,
    summary:{memberships:all.length,series:series.size,...countDates(all),categories:allCounts(all),
      adjacent_year_union_pairs:Object.values(matrix).reduce((n,v)=>n+v,0),adjacent_year_states:matrix,
      observed_pairs:{...observed,changed_series:seenChanged.size}},
    adjacent_year_boundaries:chronological,explicit_exclusions:exclusions,category_changes:changes,
    blocked_observed_pairs:blocked,source_absence_semantics:"unknown-is-not-cancelled",
    historical_edition_credit:0,template_component_credit:0,run_slot_credit:0};
}

// Verify the ATP partition of the pre-existing planner report without
// changing it. The independently pinned Slam audit owns the other partition.
export function verifyAtpParentRosterOverlay(evidence,report,independentNotHeldIds,sha256,fingerprint){
  ensure(evidence.schema==="atp-parent-roster-evidence.v1"&&evidence.status==="REVIEW_ONLY"&&
    report.schema==="atp-coverage.v1"&&report.status==="REVIEW_ONLY"&&
    Array.isArray(report.editions)&&Array.isArray(report.not_held),"overlay context");
  const candidateIds=new Set(),excludedIds=uniqueIdSet(report.not_held,"overlay exclusion IDs"),byYear=new Map();
  for(const row of report.editions){
    ensure(validId(row.id)&&!candidateIds.has(row.id)&&!excludedIds.has(row.id)&&
      Number.isSafeInteger(row.year)&&row.year>=FIRST&&row.year<=LAST,"overlay candidate identity");
    candidateIds.add(row.id);
    if(row.category==="grand_slam")continue;
    ensure(validId(row.category),"overlay ATP category");
    if(!byYear.has(row.year))byYear.set(row.year,[]);
    byYear.get(row.year).push({id:row.id,category:row.category});
  }
  for(const y of evidence.seasons){
    const rows=(byYear.get(y.year)??[]).sort((a,b)=>ordered(a.id,b.id));
    ensure(rows.length===y.dated&&fingerprint(rows,sha256)===y.dated_candidate_sha256,
      "overlay ATP candidate partition");
  }
  const expected=uniqueIdSet(evidence.explicit_exclusions.map(e=>e.edition_id),"overlay ATP exclusion evidence");
  const other=uniqueIdSet(independentNotHeldIds,"overlay independent exclusions");
  for(const id of expected)ensure(excludedIds.has(id),"overlay ATP exclusion missing");
  for(const id of other){
    ensure(!expected.has(id),"overlay source exclusion collision");
    expected.add(id);
  }
  ensure(sameSet(excludedIds,expected),"overlay exclusion partition");
  return {state:"ATP-partition-match",dated:evidence.summary.dated,
    explicit_not_held:evidence.summary.explicit_not_held,independent_exclusions:other.size,historical_edition_credit:0};
}

// Portable test helpers deliberately reseal synthetic snapshots to test the
// semantic guards beyond the actual production pins.
export function runAtpParentRosterEvidenceTests(sha256,fingerprint,parseReviewJson,publishedDay){
  const tests=[];
  const check=(name,fn)=>{try{
    if(fn()!==true)throw Error("assertion failed");
    tests.push({name:"parent roster evidence: "+name,pass:true});
  }catch(e){tests.push({name:"parent roster evidence: "+name,pass:false,error:String(e)});}};
  const reject=(name,fn,reason)=>check(name,()=>{try{fn();}catch(e){return String(e).includes(reason);}return false;});
  function fixture(){
    const parent={schema_version:"tennis.atp_tour_reference_seasons.v1",from_year:1990,to_year:2026,seasons_count:37,
      category_source_package_id:"atp_tour_1990_2026_category",series_source_package_id:"atp_tour_1990_2026_series",
      historical_absence_semantics:"Missing means unverified, NOT nonexistent or cancelled",seasons:[]};
    const calendar={package_id:"atp_tour_1990_2026_calendar",package_type:"Calendar",schema_version:1,source_version:1,entities:[]};
    for(let y=1990;y<=2026;y++){
      const tier=y<=2008?"atp_international_series":"atp_250";
      const other=y<=2008?"atp_international_series_gold":"atp_500";
      const members={finals_synthetic:"atp_finals",shift_synthetic:y>=2015?other:tier};
      if(y===2000||y===2002)members.gap_synthetic=y===2000?tier:other;
      if(y===2019||y===2020||y===2022)members.cancel_synthetic=y===2019?tier:other;
      if(y===2008)members.old_identity_synthetic=tier;
      if(y===2009)members.new_identity_synthetic=tier;
      if(y===2026)members.provisional_synthetic=tier;
      const notHeld=y===2020?["cancel_synthetic"]:[];
      const categories=[...new Set(Object.values(members))];
      const counts=Object.fromEntries(tiersOf(y).map(c=>[c,Object.entries(members).filter(([id,k])=>k===c&&!notHeld.includes(id)).length]));
      parent.seasons.push({year:y,era:eraOf(y),category_ids:categories,series_category_ids:members,
        known_not_held_series_ids:notHeld,edition_assertion:"none; reference membership does not prove played annual edition",
        source_coverage:"partial_historical_reference_not_complete_atp_tour_census",
        played_tier_roster_validation:{not_an_edition_calendar:true,
          status:y===2026?"provisional_calendar_not_final_results":"played_tour_tiers_reconciled_to_atp_results_archive",
          played_counts:y===2026?null:counts}});
      const status=y===2026?PROVISIONAL:y===2003?"verified_atp_results_archive_with_separate_finals_historical_window":"verified_results_archive";
      if(y<FIRST)continue;
      calendar.entities.push({entity_kind:COVERAGE,entity_schema_version:1,valid:true,references:[],
        source_entity_id:"season_"+y+"_date_coverage",payload:{atp_season_year:y,year_source_status:status,
          date_coverage_state:STATUS[status],known_not_held_series_ids:[...notHeld],undated_series_ids:[],
          roster_series_count:Object.keys(members).length,dated_series_count:Object.keys(members).length-notHeld.length,
          no_fabricated_dates:true,not_squash_rules:true}});
      for(const [id,c] of Object.entries(members)){
        if(notHeld.includes(id))continue;
        const start=y===2000&&id==="shift_synthetic"?"1999-12-27":y+"-01-03";
        const end=y===2000&&id==="shift_synthetic"?"2000-01-02":y+"-01-09";
        const first=publishedDay(start),last=publishedDay(end),m=first-weekday(first)+1,endM=last-weekday(last)+1;
        const weeks=Array.from({length:(endM-m)/7+1},(_,i)=>isoWeek(m+7*i));
        calendar.entities.push({entity_kind:OCCURRENCE,entity_schema_version:1,valid:true,
          source_entity_id:"atp_"+y+"_"+id,references:[
            {expected_entity_kind:"tennis.category.reference.v1",minimum_schema_version:1,
              source_entity_id:c,source_package_id:parent.category_source_package_id},
            {expected_entity_kind:"tennis.series.reference.v1",minimum_schema_version:1,
              source_entity_id:id,source_package_id:parent.series_source_package_id}],
          payload:{atp_season_year:y,series_id:id,category_id:c,year_source_state:status,
            start_date:start,end_date:end,duration_days_inclusive:last-first+1,start_calendar_year:yearOfDay(first),
            start_year_week:isoWeek(first),end_year_week:isoWeek(last),iso_weeks_occupied:weeks,
            no_match_or_result_claim:true,not_squash_rules:true,run_week_projection:"not_applied_source_only"}});
      }
    }
    return {parent,calendar};
  }
  const parentYear=(f,y)=>f.parent.seasons.find(s=>s.year===y);
  const coverage=(f,y)=>f.calendar.entities.find(e=>e.entity_kind===COVERAGE&&e.payload.atp_season_year===y);
  const occurrence=(f,y,id="shift_synthetic")=>f.calendar.entities.find(e=>e.entity_kind===OCCURRENCE&&
    e.payload.atp_season_year===y&&e.payload.series_id===id);
  function run(change=()=>{},wrongPin=false){
    const f=fixture();change(f);
    const a=JSON.stringify(f.parent),b=JSON.stringify(f.calendar);
    return auditAtpParentRoster(a,b,wrongPin?sha256("wrong"):sha256(a),sha256(b),
      sha256,fingerprint,parseReviewJson,publishedDay);
  }
  check("all seasons and zero approval",()=>{const r=run();return r.seasons.length===27&&
    r.historical_edition_credit===0&&r.template_component_credit===0&&r.run_slot_credit===0&&
    r.summary.memberships===r.summary.dated+r.summary.explicit_not_held;});
  check("same-category cross-era pair separate from changes",()=>{const r=run();return r.summary.observed_pairs.cross_era_dated===2&&
    r.summary.observed_pairs.cross_era_changed===1&&r.summary.observed_pairs.within_era_changed===1;});
  check("gap never bridges category change",()=>{const r=run();return r.blocked_observed_pairs.some(p=>p.series_id==="gap_synthetic"&&
    p.state==="source-gap-unverified")&&!r.category_changes.some(p=>p.series_id==="gap_synthetic");});
  check("gap before cancellation precedence",()=>{const r=run();const p=r.blocked_observed_pairs.filter(p=>p.series_id==="cancel_synthetic");
    return p.length===2&&p.some(x=>x.state==="explicit-not-held-boundary")&&p.some(x=>x.state==="source-gap-unverified")&&
      !r.category_changes.some(x=>x.series_id==="cancel_synthetic");});
  check("explicit cancellation category comes from that year",()=>{const x=run().explicit_exclusions[0];return x.year===2020&&
    x.category==="atp_500"&&x.state==="explicit-not-held";});
  check("unobserved series not treated as cancelled or renamed",()=>{const r=run();return r.explicit_exclusions.length===1&&
    !r.category_changes.some(x=>x.series_id.includes("identity"))&&
    r.summary.adjacent_year_states["dated->absent-unverified"]>0;});
  check("provisional status and unavailable tier count kept",()=>{const r=run(),y=r.seasons.at(-1);return y.source_status===PROVISIONAL&&
    y.provisional_dated===y.dated&&y.tier_evidence==="provisional-counts-unavailable"&&r.summary.observed_pairs.provisional_dated_pairs===2;});
  check("year-label identity vs preceding civil date",()=>{const r=run();return r.seasons[0].year===2000&&r.seasons[0].outside_label_year===1;});
  check("known ISO week boundaries independent fixed vectors",()=>JSON.stringify(isoWeek(publishedDay("2021-01-01")))===
    '{"iso_week":53,"iso_year":2020}'&&JSON.stringify(isoWeek(publishedDay("2021-01-04")))==='{"iso_week":1,"iso_year":2021}');
  check("order invariant after separate fixture reseal",()=>{
    const a=run(),b=run(f=>{f.parent.seasons.reverse();f.calendar.entities.reverse();});
    delete a.parent_source_sha256;delete a.calendar_source_sha256;delete b.parent_source_sha256;delete b.calendar_source_sha256;
    return fingerprint(a,sha256)===fingerprint(b,sha256);
  });
  reject("wrong pin",()=>run(()=>{},true),"source identity");
  reject("duplicate parent year",()=>run(f=>f.parent.seasons[10].year=2001),"duplicate/invalid parent season");
  reject("coverage identity",()=>run(f=>coverage(f,2000).source_entity_id="wrong"),"coverage identity");
  reject("duplicate coverage",()=>run(f=>f.calendar.entities.push(coverage(f,2000))),"coverage identity");
  reject("duplicate dated member",()=>run(f=>f.calendar.entities.push(occurrence(f,2000))),"duplicate dated membership");
  reject("wrong occurrence ID",()=>run(f=>occurrence(f,2000).source_entity_id="wrong"),"occurrence identity");
  reject("wrong category reference",()=>run(f=>occurrence(f,2000).references[0].source_entity_id="wrong"),"occurrence reference identity");
  reject("wrong parent category",()=>run(f=>{parentYear(f,2000).series_category_ids.shift_synthetic="atp_international_series_gold";
    parentYear(f,2000).category_ids.push("atp_international_series_gold");}),"parent/calendar category or membership mismatch");
  reject("unknown membership category",()=>run(f=>parentYear(f,2000).series_category_ids.shift_synthetic="unknown"),"parent category partition");
  reject("duplicate parent cancellation",()=>run(f=>parentYear(f,2020).known_not_held_series_ids.push("cancel_synthetic")),"parent known-not-held list");
  reject("cancellation mismatch",()=>run(f=>coverage(f,2020).payload.known_not_held_series_ids=[]),"parent/calendar cancellation mismatch");
  reject("duplicate calendar cancellation",()=>run(f=>coverage(f,2020).payload.known_not_held_series_ids.push("cancel_synthetic")),"calendar known-not-held list");
  reject("cancelled category lost",()=>run(f=>{delete parentYear(f,2020).series_category_ids.cancel_synthetic;
    parentYear(f,2020).category_ids=Object.values(parentYear(f,2020).series_category_ids);}),"parent cancelled outside membership");
  reject("undated unknown must stop",()=>run(f=>coverage(f,2000).payload.undated_series_ids.push("unknown")),"undated coverage unresolved");
  reject("dated plus explicit cancellation",()=>run(f=>{const s=parentYear(f,2000),c=coverage(f,2000).payload;
    s.known_not_held_series_ids.push("shift_synthetic");c.known_not_held_series_ids.push("shift_synthetic");
    c.roster_series_count++;s.series_category_ids.extra_synthetic="atp_international_series";}),"dated/not-held overlap");
  reject("missing dated row",()=>run(f=>{f.calendar.entities=f.calendar.entities.filter(e=>e!==occurrence(f,2000));}),"coverage count mismatch");
  reject("occurrence/coverage state mismatch",()=>run(f=>occurrence(f,2000).payload.year_source_state=PROVISIONAL),"occurrence/coverage status mismatch");
  reject("2026 incorrectly final",()=>run(f=>{const p=coverage(f,2026).payload;p.year_source_status="verified_results_archive";p.date_coverage_state=STATUS[p.year_source_status];}),"coverage/source state");
  reject("provisional null is not zero",()=>run(f=>parentYear(f,2026).played_tier_roster_validation.played_counts={}),"provisional tier counts unavailable");
  reject("parent archive tier totals do not match",()=>run(f=>parentYear(f,2000).played_tier_roster_validation.played_counts.atp_international_series=99),"parent tier count mismatch");
  reject("reversed date or bad duration",()=>run(f=>occurrence(f,2000).payload.duration_days_inclusive=11),"date duration/start year");
  reject("ISO week wrong",()=>run(f=>occurrence(f,2000).payload.iso_weeks_occupied[0].iso_week=99),"ISO week projection");
  reject("claimed Run week not source-only",()=>run(f=>occurrence(f,2000).payload.run_week_projection="W1"),"calendar source-only context");
  function overlay(change=()=>{}){
    const evidence=run(),f=fixture(),report={schema:"atp-coverage.v1",status:"REVIEW_ONLY",
      editions:f.calendar.entities.filter(e=>e.entity_kind===OCCURRENCE).map(e=>({
        id:e.source_entity_id,year:e.payload.atp_season_year,category:e.payload.category_id})),
      not_held:evidence.explicit_exclusions.map(e=>e.edition_id)};
    report.editions.push({id:"synthetic_slam",year:2000,category:"grand_slam"});
    report.not_held.push("synthetic_cancelled_slam");
    change(report);
    const before=JSON.stringify(report);
    const result=verifyAtpParentRosterOverlay(evidence,report,["synthetic_cancelled_slam"],sha256,fingerprint);
    ensure(before===JSON.stringify(report),"overlay mutated report");
    return result;
  }
  check("exact planner ATP partition preserves independent Slam and no credit",()=>overlay().state==="ATP-partition-match"&&overlay().historical_edition_credit===0);
  reject("ATP falsely classified as Slam",()=>overlay(r=>r.editions[0].category="grand_slam"),"overlay ATP candidate partition");
  reject("ATP category changed in planner",()=>overlay(r=>r.editions[0].category="atp_250"),"overlay ATP candidate partition");
  reject("ATP key substituted in planner",()=>overlay(r=>r.editions[0].id="synthetic_other"),"overlay ATP candidate partition");
  reject("missing explicit ATP exception",()=>overlay(r=>r.not_held.shift()),"overlay ATP exclusion missing");
  reject("candidate also excluded",()=>overlay(r=>r.not_held.push(r.editions[0].id)),"overlay candidate identity");
  reject("unexpected exclusion is not inferred as ATP or Slam",()=>overlay(r=>r.not_held.push("invented_exclusion")),"overlay exclusion partition");
  reject("missing independently pinned exclusion",()=>overlay(r=>r.not_held.pop()),"overlay exclusion partition");
  return {passed:tests.filter(t=>t.pass).length,total:tests.length,tests};
}
