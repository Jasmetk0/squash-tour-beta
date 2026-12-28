// Read-only evidence routing on a previously verified opening-season study.
// No source fetching, raw-text output, historical policy or production bindings.
// The planner injects its exact hashing/canonicalization and published-day check.
const KIND="tennis.calendar.occurrence.reference.v1";
const fail=message=>{throw new Error("Opening source evidence: "+message);};
const requireEvidence=(ok,message)=>{if(!ok)fail(message);};
const ordered=(a,b)=>a<b?-1:a>b?1:0;
const hex=value=>typeof value==="string"&&/^[0-9a-f]{64}$/.test(value);
const Q_CONTEXT=/\bQ\b|kvalifikac/iu;
const RANGE=/\d{1,2}\.?\s*[–-]\s*\d{1,2}\.\s*\d{1,2}\./u;
const HYPOTHETICAL=/pravděpodob|rekonstr|odhad|obvykl|předpoklad|pracovn|hypot|předchoz|předcházej|víkend|typick|pouze|nikoli|nikoliv/iu;
const MAIN_RANGE=/^-\s*(?:(?:Nominální|Kalendářní)\s+)?Main(?:\s+kalendář)?\s+(\d{1,2})\.\s*[–-]\s*(\d{1,2})\.\s*(\d{1,2})\.\s*(2000)\b/u;
const ENTRY_NUMBER="(?<![\\p{L}\\p{N}])(?:[0-9]{1,2}|čtyř(?:i|í|ech|em|mi)|tř(?:i|í|ech|em|emi)|dv(?:a|ě|ou|ěma|ěmi)|jed(?:en|na|no|noho|nomu|ním|nou|né)|jedin\\p{L}*|nula)";
const AWARD_MARKERS={
  six_stage_vector_wording:/W\/F\/SF\/QF\/R\d+\/R\d+\s*=\s*(?:\d+\/){5}\d+\b/iu,
  dual_system_table_wording:/\|\s*Fáze\s*\|\s*Race\s*\|\s*Entry\s*\|/iu,
  derived_entry_multiplier_wording:/Kandidátní Entry(?: System)? pětinásobek Race/iu,
  q_bonus_wording:/bonus Q|Q bonus/iu,
  q_loser_wording:/poražených Q|Q (?:body|bodová tabulka).*poražených|Q(?:\d+)?[–/]Q\d+.*neověř|úplné Q body|Úplná Q stupnice|úplná Q bodová tabulka/iu
};

function section(text,code){
  const lines=text.split("\n");
  const starts=lines.flatMap((line,i)=>new RegExp("^### "+code+"\\s").test(line)?[i]:[]);
  requireEvidence(starts.length===1,"missing or duplicate section "+code);
  const start=starts[0]+1;
  let end=start;
  while(end<lines.length&&!/^###\s/.test(lines[end]))end++;
  return lines.slice(start,end).map((text,i)=>({line:start+i+1,text,wording:text.replaceAll("*","")}));
}
function anchor(row,sha256){
  return {line_start:row.line,line_end:row.line,sha256:sha256(row.text)};
}
function markerRows(rows,pattern,sha256){
  return rows.filter(r=>pattern.test(r.wording)).map(r=>anchor(r,sha256));
}
function iso(year,month,day){
  return year+"-"+month.padStart(2,"0")+"-"+day.padStart(2,"0");
}
function mainJoin(rows,calendar,sha256,fingerprint,publishedDay){
  const reference={id:calendar.source_entity_id,year:calendar.payload.atp_season_year,
    category:calendar.payload.category_id,start:calendar.payload.start_date,
    end:calendar.payload.end_date,source_state:calendar.payload.year_source_state};
  requireEvidence(reference.year===2000&&reference.category==="atp_international_series"&&
    reference.source_state==="verified_results_archive","calendar reference context");
  const first=publishedDay(reference.start),last=publishedDay(reference.end);
  requireEvidence(first<=last,"reversed calendar interval");
  const candidate=rows.flatMap(row=>{
    const m=MAIN_RANGE.exec(row.wording);return m?[{row,m}]:[];
  });
  const result={calendar_projection:reference,calendar_projection_sha256:fingerprint(reference,sha256),
    eligible_as_planned_slots:0};
  if(candidate.length!==1)return {...result,state:candidate.length===0?
    "main-range-unresolved":"main-range-ambiguous",anchors:candidate.map(c=>anchor(c.row,sha256))};
  const {row,m}=candidate[0];
  const observed={start:iso(m[4],m[3],m[1]),end:iso(m[4],m[3],m[2])};
  let valid=false;
  try {valid=publishedDay(observed.start)<=publishedDay(observed.end);}
  catch{/* Invalid profile wording is not an authoritative interval. */}
  if(!valid)return {...result,state:"main-range-invalid",anchors:[anchor(row,sha256)]};
  return {...result,state:observed.start===reference.start&&observed.end===reference.end?
    "source-join-match":"source-join-conflict",observed,anchors:[anchor(row,sha256)]};
}
function qualificationRoutes(rows,sha256){
  const fragments=[],mainReferences=[];
  for(const row of rows){
    if(/^\s*-\s*(?:\w+\s+)?Q\b/iu.test(row.wording)&&RANGE.test(row.wording)&&/\bMain\b/iu.test(row.wording))
      mainReferences.push(anchor(row,sha256));
    // Preserve only lexical signals; a separate source interpretation is
    // mandatory even when a Q-containing fragment looks like a date range.
    const signals=row.wording.split(/(?<=[.!?;])\s+(?=[\p{Lu}])/u)
      .filter(s=>Q_CONTEXT.test(s)&&RANGE.test(s)&&!/\bMain\b/iu.test(s));
    if(signals.length)fragments.push({...anchor(row,sha256),fragment_count:signals.length,
      hypothetical_count:signals.filter(s=>HYPOTHETICAL.test(s)).length});
  }
  return {state:"planned-window-unresolved",fragments,main_date_references:mainReferences,
    planned_slot_credit:0};
}
function countWord(token){
  return new RegExp(ENTRY_NUMBER+"\\s+(?:řádn\\p{L}*\\s+)?"+token+"\\b","giu");
}
function entryRoutes(rows,sha256){
  const lead=rows.find(r=>/^\s*-\s/.test(r.wording));
  const leadWording=lead?.wording.split(/[.;](?:\s|$)/u)[0]??"";
  const mainScope=/\bMain\b|Archivní pavouk pořadatele/iu.test(leadWording);
  const main_markers={};
  for(const token of ["Q","WC","LL","PR","DA","SE"]){
    const hits=mainScope?[...leadWording.matchAll(countWord(token))]:[];
    main_markers[token]=hits.length===1?{
      state:/rekonstr/iu.test(leadWording)?"reconstruction-wording":"count-wording",
      anchor:anchor(lead,sha256)}:{state:hits.length>1?"ambiguous":"not-captured"};
  }
  const qPdfWc=new RegExp("\\bQ\\s+PDF\\s*:\\s*"+ENTRY_NUMBER+"\\s+WC\\b","iu");
  const q_wc=markerRows(rows,qPdfWc,sha256);
  const no_ll=markerRows(rows,/žádn\p{L}*\s+(?:explicitní\s+)?(?:(?:značk\p{L}*|označen\p{L}*)\s+)?LL\b/iu,sha256);
  return {state:"nominal-admission-unresolved",main_markers,qualification_wc_wording:q_wc,
    ll_absence_of_marker_wording:no_ll,nominal_slot_credit:0};
}
function awardRoutes(rows,sha256){
  return {state:"historical-award-policy-unresolved",markers:Object.fromEntries(
    Object.entries(AWARD_MARKERS).map(([name,re])=>[name,markerRows(rows,re,sha256)])),
    complete_table_credit:0};
}

export function auditOpeningSourceEvidence(study,files,atp,calendarSha,sha256,fingerprint,publishedDay){
  // The caller must have verified the entire pinned corpus and ATP calendar
  // before passing them here (openingReview + coverageReport). Recheck the
  // exact linked scope, each normalized member and calendar identity.
  const scope=study.scope;
  requireEvidence(study.schema==="opening-paired-component-research.v1"&&
    study.status==="REVIEW_ONLY"&&scope.payload.version==="opening-2000-m32-q32.v1"&&
    hex(scope.digest)&&fingerprint(scope.payload,sha256)===scope.digest&&hex(calendarSha),"scope identity");
  const members=[...scope.payload.members].sort((a,b)=>ordered(a.edition_id,b.edition_id));
  const ids=new Set(members.map(m=>m.edition_id));
  requireEvidence(members.length===14&&ids.size===14,"exact member count");
  const sourceFiles=new Map();
  for(const [name,text] of files){
    requireEvidence(!sourceFiles.has(name),"duplicate source file");
    sourceFiles.set(name,text);
  }
  const calendarRows=new Map();
  for(const r of atp.entities){
    if(r.entity_kind!==KIND||!ids.has(r.source_entity_id))continue;
    requireEvidence(!calendarRows.has(r.source_entity_id),"duplicate calendar occurrence");
    calendarRows.set(r.source_entity_id,r);
  }
  requireEvidence(calendarRows.size===14,"missing calendar occurrence");
  const rows=members.map(member=>{
    const match=/^atp_2000_([a-z0-9_]+)$/.exec(member.edition_id);
    requireEvidence(match&&hex(member.source_sha256)&&member.source_state==="work-in-progress"&&
      ["T","E","R","B"].every(g=>member.gates[g]==="unresolved"),"member context");
    const text=sourceFiles.get(match[1]+".md");
    requireEvidence(typeof text==="string"&&sha256(text)===member.source_sha256&&!text.includes("\r"),
      "source identity");
    const timing=section(text,"T"),entry=section(text,"E"),award=section(text,"B"),ranking=section(text,"R");
    return {edition_id:member.edition_id,source_sha256:member.source_sha256,
      main:mainJoin(timing,calendarRows.get(member.edition_id),sha256,fingerprint,publishedDay),
      qualification:qualificationRoutes(timing,sha256),entry:entryRoutes(entry,sha256),
      award:awardRoutes(award,sha256),ranking:{state:"historical-ranking-policy-unresolved",
        rulebook_wording:markerRows(ranking,/rulebook/iu,sha256)}};
  });
  const count=fn=>rows.filter(fn).length;
  return {schema:"opening-source-evidence.v1",status:"REVIEW_ONLY",private_output:"required",
    scope_sha256:scope.digest,calendar_source_sha256:calendarSha,rows,
    summary:{members:rows.length,main_join_match:count(r=>r.main.state==="source-join-match"),
      main_join_conflict:count(r=>r.main.state==="source-join-conflict"),
      main_join_unresolved:count(r=>!["source-join-match","source-join-conflict"].includes(r.main.state)),
      q_range_fragments:count(r=>r.qualification.fragments.length>0),
      q_hypothetical_fragments:count(r=>r.qualification.fragments.some(f=>f.hypothetical_count>0)),
      q_main_reference_wording:count(r=>r.qualification.main_date_references.length>0),
      main_entry_markers:Object.fromEntries(["Q","WC","LL","PR","DA","SE"].map(token=>[token,
        Object.fromEntries(["count-wording","reconstruction-wording","ambiguous","not-captured"].map(s=>[
          s,count(r=>r.entry.main_markers[token].state===s)]))])),
      q_wc_wording:count(r=>r.entry.qualification_wc_wording.length>0),
      ll_absence_of_marker_wording:count(r=>r.entry.ll_absence_of_marker_wording.length>0),
      award_markers:Object.fromEntries(Object.keys(AWARD_MARKERS).map(name=>[
        name,count(r=>r.award.markers[name].length>0)])),
      ranking_rulebook_wording:count(r=>r.ranking.rulebook_wording.length>0)},
    planned_qualification_credit:0,nominal_admission_credit:0,complete_award_tables:0,
    complete_ranking_policies:0,historical_edition_credit:0};
}


// Portable tests for the standalone module, same injected hash/date primitives.
export function runOpeningSourceEvidenceTests(sha256,fingerprint,publishedDay){
  const tests=[];
  const check=(name,fn)=>{try{
    if(fn()!==true)throw Error("assertion failed");
    tests.push({name:"source evidence: "+name,pass:true});
  }catch(e){tests.push({name:"source evidence: "+name,pass:false,error:String(e)});}};
  const reject=(name,fn,pattern)=>check(name,()=>{try{fn();}catch(e){return String(e).includes(pattern);}return false;});
  function fixture(){
    const files=[],members=[],entities=[];
    for(let i=0;i<14;i++){
      const label="example_"+i,id="atp_2000_"+label;
      const text=["### T timing","- Main 3.–9. 1. 2000","- Q 1.–2. 1. je pouze hypotetický předchozí víkend.",
        "- Q PDF nese Main datum 3.–9. 1.","### E entry","- Main skutečnost: 3 Q, 2 WC; žádné explicitní LL.",
        "- Originální Q PDF: 2 WC","### B award","W/F/SF/QF/R16/R32 = 1/2/3/4/5/6",
        "| Fáze | Race | Entry |","Kandidátní Entry pětinásobek Race","Q bonus a úplné Q body neověřeny.",
        "### R rule","Originální rulebook neověřen."].join("\n");
      files.push([label+".md",text]);
      members.push({edition_id:id,source_sha256:sha256(text),source_state:"work-in-progress",
        gates:{T:"unresolved",E:"unresolved",R:"unresolved",B:"unresolved"}});
      entities.push({entity_kind:KIND,source_entity_id:id,payload:{atp_season_year:2000,
        category_id:"atp_international_series",start_date:"2000-01-03",end_date:"2000-01-09",
        year_source_state:"verified_results_archive"}});
    }
    const scope={payload:{version:"opening-2000-m32-q32.v1",members}};
    scope.digest=fingerprint(scope.payload,sha256);
    return {study:{schema:"opening-paired-component-research.v1",status:"REVIEW_ONLY",scope},
      files,atp:{entities},calendarSha:sha256("synthetic calendar")};
  }
  function rehash(f){f.study.scope.digest=fingerprint(f.study.scope.payload,sha256);}
  function replaceProfile(f,replace){
    f.files[0][1]=replace(f.files[0][1]);
    f.study.scope.payload.members[0].source_sha256=sha256(f.files[0][1]);
    rehash(f);
  }
  function run(change=()=>{}){
    const f=fixture();change(f);
    return auditOpeningSourceEvidence(f.study,f.files,f.atp,f.calendarSha,sha256,fingerprint,publishedDay);
  }
  check("all 14 calendar joins but no historical or planned credits",()=>{
    const r=run();return r.summary.main_join_match===14&&r.summary.main_join_conflict===0&&
      r.planned_qualification_credit===0&&r.nominal_admission_credit===0&&
      r.complete_award_tables===0&&r.complete_ranking_policies===0&&r.historical_edition_credit===0;
  });
  check("Q contextual range, hypothetical and Main-date reference stay distinct",()=>{
    const r=run();return r.summary.q_range_fragments===14&&r.summary.q_hypothetical_fragments===14&&
      r.summary.q_main_reference_wording===14&&r.rows.every(row=>
        row.qualification.state==="planned-window-unresolved"&&!Object.hasOwn(row.qualification,"planned_start"));
  });
  check("anchor hashes exact original physical line",()=>{
    const p=run().rows[0].main.anchors[0];
    return p.line_start===2&&p.line_end===2&&p.sha256===sha256("- Main 3.–9. 1. 2000");
  });
  check("calendar row projection is independently fingerprinted",()=>{
    const p=run().rows[0].main;
    return p.calendar_projection_sha256===fingerprint(p.calendar_projection,sha256);
  });
  check("date mismatch surfaced rather than silently clamped",()=>{
    const r=run(f=>{f.atp.entities[0].payload.end_date="2000-01-10";});
    return r.summary.main_join_match===13&&r.summary.main_join_conflict===1;
  });
  check("invalid profile date cannot become source match",()=>{
    const r=run(f=>replaceProfile(f,t=>t.replace("3.–9. 1. 2000","30.–31. 2. 2000")));
    return r.rows[0].main.state==="main-range-invalid"&&r.summary.main_join_unresolved===1;
  });
  check("duplicate explicit Main wording stays ambiguous",()=>{
    const r=run(f=>replaceProfile(f,t=>t.replace("### E entry","- Main 3.–9. 1. 2000\n### E entry")));
    return r.rows[0].main.state==="main-range-ambiguous"&&r.summary.main_join_unresolved===1;
  });
  check("unlabelled date is not a Main interval",()=>{
    const r=run(f=>replaceProfile(f,t=>t.replace("- Main 3.–9. 1. 2000","- Q 3.–9. 1. 2000")));
    return r.rows[0].main.state==="main-range-unresolved";
  });
  check("observed counts never become nominal slots and absence is not zero",()=>{
    const r=run();
    return r.summary.main_entry_markers.Q["count-wording"]===14&&
      r.summary.main_entry_markers.WC["count-wording"]===14&&
      r.summary.main_entry_markers.LL["not-captured"]===14&&r.summary.ll_absence_of_marker_wording===14&&
      r.summary.q_wc_wording===14&&!Object.hasOwn(r.rows[0].entry.main_markers.LL,"value");
  });
  check("explicit zero wording distinct from missing, still not nominal",()=>{
    const r=run(f=>replaceProfile(f,t=>t.replace("3 Q, 2 WC","3 Q, 0 DA")));
    return r.summary.main_entry_markers.DA["count-wording"]===1&&
      r.summary.main_entry_markers.DA["not-captured"]===13&&r.nominal_admission_credit===0;
  });
  check("reconstruction distinct from count wording",()=>{
    const r=run(f=>replaceProfile(f,t=>t.replace("Main skutečnost:","Main rekonstruovaný:")));
    return r.summary.main_entry_markers.Q["reconstruction-wording"]===1;
  });
  check("separate awards routing, no raw vectors or zero inference",()=>{
    const r=run();
    return Object.values(r.summary.award_markers).every(n=>n===14)&&
      !JSON.stringify(r).includes("1/2/3/4/5/6")&&
      r.rows.every(row=>row.award.state==="historical-award-policy-unresolved");
  });
  check("normalization of file and calendar order",()=>{
    const a=run(),b=run(f=>{f.files.reverse();f.atp.entities.reverse();});
    return fingerprint(a,sha256)===fingerprint(b,sha256);
  });
  reject("source byte change",()=>run(f=>{f.files[0][1]+="x";}),"source identity");
  reject("missing source",()=>run(f=>{f.files.shift();}),"source identity");
  reject("duplicate source",()=>run(f=>{f.files.push(f.files[0]);}),"duplicate source file");
  reject("calendar duplicate",()=>run(f=>{f.atp.entities.push(f.atp.entities[0]);}),"duplicate calendar occurrence");
  reject("calendar missing",()=>run(f=>{f.atp.entities.shift();}),"missing calendar occurrence");
  reject("calendar provisional state",()=>run(f=>{
    f.atp.entities[0].payload.year_source_state="provisional_published_schedule";
  }),"calendar reference context");
  reject("invalid reversed calendar dates",()=>run(f=>{f.atp.entities[0].payload.end_date="2000-01-01";}),"reversed calendar interval");
  reject("changed scope hash",()=>run(f=>{f.study.scope.digest=sha256("substituted");}),"scope identity");
  reject("duplicate member",()=>run(f=>{
    f.study.scope.payload.members[0]=f.study.scope.payload.members[1];rehash(f);
  }),"exact member count");
  reject("invented resolved gate",()=>run(f=>{
    f.study.scope.payload.members[0].gates.B="plain-check";rehash(f);
  }),"member context");
  reject("duplicate section",()=>run(f=>replaceProfile(f,t=>t+"\n### T timing")),"missing or duplicate section");
  return {passed:tests.filter(t=>t.pass).length,total:tests.length,tests};
}
