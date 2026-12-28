// Private research routing for the seven remaining ordinary paired-size groups
// in the pinned 2000 opening-season index. No templates, rules or approvals.
const GROUPS=[
  ["size-m32-q16",32,16,{atp_international_series_gold:3}],
  ["size-m48-q24",48,24,{atp_international_series_gold:2,tennis_masters_series:2}],
  ["size-m48-q48",48,48,{atp_international_series:1}],
  ["size-m56-q28",56,28,{atp_international_series_gold:4}],
  ["size-m56-q56",56,56,{atp_international_series:1}],
  ["size-m64-q32",64,32,{tennis_masters_series:6}],
  ["size-m96-q48",96,48,{tennis_masters_series:1}]
];
const GATES=["I","T","H","E","D","R","B","P","Z"];
const GATE_STATES=["plain-check","qualified-check","unresolved"];
const MARKERS={
  attendance_wording:/hráčů|obsazen|hráči/iu,
  grid_wording:/pozic(?:e|í|ový|ích|ovém)|pavouk/iu,
  bye_wording:/\bBYE\b/iu,
  zero_bye_wording:/\b(?:bez|0) BYE\b/iu,
  seed_wording:/seed|nasaz/iu,
  seed_position_wording:/seedov|nasazovac|nasazených pozic|seed.*pozic|pozic.*seed/iu,
  section_wording:/sekc(?:e|í)/iu,
  substitution_wording:/náhrad|nahrad|odstoup|nahrazen|stáhl/iu,
  uncertainty_wording:/rekonstr|odhad|pravděpodob|nedolož|nejas|nejist|nepotvr|\?/iu
};
const hex=s=>typeof s==="string"&&/^[0-9a-f]{64}$/.test(s);
const requireGeometry=(ok,reason)=>{if(!ok)throw Error("Opening geometry evidence: "+reason);};
const ordered=(a,b)=>a<b?-1:a>b?1:0;
const sortedEntries=obj=>Object.entries(obj).sort((a,b)=>ordered(a[0],b[0]));
const sameObject=(a,b)=>JSON.stringify(sortedEntries(a))===JSON.stringify(sortedEntries(b));
const anchor=(row,sha256)=>({line_start:row.line,line_end:row.line,sha256:sha256(row.text)});

function structureLines(text){
  const lines=text.split("\n");
  const starts=lines.flatMap((line,i)=>/^### D\s/u.test(line)?[i]:[]);
  requireGeometry(starts.length===1,"structure section");
  let end=starts[0]+1;
  while(end<lines.length&&!/^###\s/u.test(lines[end]))end++;
  const rows=lines.slice(starts[0]+1,end).map((text,i)=>({
    text,line:starts[0]+i+2,wording:text.replaceAll("*","")
  }));
  const main=rows.filter(r=>/^- Main:?[ \t]*\d/u.test(r.wording));
  const q=rows.filter(r=>/^- Q:?[ \t]*\d/u.test(r.wording));
  requireGeometry(main.length===1&&q.length===1&&q[0].line===main[0].line+1,"distinct adjacent Main/Q lines");
  requireGeometry(!/(?:^|[.] )Q:?[ \t]*\d/u.test(main[0].wording),"inline Q ambiguous");
  return {main:main[0],q:q[0],other:rows.filter(r=>
    r.line!==main[0].line&&r.line!==q[0].line&&r.text.trim()!=="")};
}
function roleEvidence(row,role,projected,sha256){
  const n=Number(row.wording.match(/^- (?:Main|Q):?[ \t]*(\d+)/u)?.[1]);
  const explicitGridRemap=role==="main"&&projected===56&&n===64&&
    /^- Main:?[ \t]*64pozicový pavouk, 56 hráčů/u.test(row.wording);
  requireGeometry(n===projected||explicitGridRemap,"printed size vs pair");
  return {anchor:anchor(row,sha256),printed_leading_size:n,
    pair_projection:projected,projection_relation:explicitGridRemap?
      "explicit-grid-to-field-wording":"same-leading-size",
    markers:Object.fromEntries(Object.entries(MARKERS).map(([k,re])=>[k,re.test(row.wording)?"present-wording":"not-captured"])),
    nominal_field_state:"unresolved",actual_attendance_state:"unresolved",
    seed_policy_state:"unresolved",bye_policy_state:"unresolved"};
}
function summarize(rows){
  const count=fn=>rows.filter(fn).length;
  return {members:rows.length,
    categories:rows.reduce((acc,r)=>{acc[r.category]=(acc[r.category]??0)+1;return acc;},{}),
    gates:Object.fromEntries(GATES.map(g=>[g,
      Object.fromEntries(GATE_STATES.map(s=>[s,count(r=>r.gates[g]===s)]))])),
    roles:Object.fromEntries(["main","q"].map(role=>[role,
      Object.fromEntries(Object.keys(MARKERS).map(k=>[k,count(r=>r[role].markers[k]==="present-wording")]))])),
    explicit_main_grid_remap:count(r=>r.main.projection_relation==="explicit-grid-to-field-wording"),
    other_structure_lines:count(r=>r.other_structure_anchors.length>0)};
}

export function auditOpeningGeometryEvidence(index,files,expectedIndexSha,sha256,fingerprint,openingPair,openingGateMarkers){
  // The actual caller pins the entire index and profile corpus; the index
  // digest is passed explicitly so a new source cannot silently reuse the cohort.
  requireGeometry(index.schema==="opening-size-review.v1"&&index.status==="REVIEW_ONLY"&&
    index.edition_count===69&&index.batches.length===9&&index.separate.length===9&&
    index.checks.length===42&&index.historical_edition_credit===0&&hex(expectedIndexSha)&&
    fingerprint(index,sha256)===expectedIndexSha,"opening index identity");
  const allIds=new Set(),byBatch=new Map();
  for(const b of index.batches){
    requireGeometry(!byBatch.has(b.payload.id)&&b.digest===fingerprint(b.payload,sha256)&&
      b.payload.kind==="research-size","batch identity");
    byBatch.set(b.payload.id,b);
    for(const r of b.payload.members){
      requireGeometry(!allIds.has(r.edition_id),"duplicate index member");
      allIds.add(r.edition_id);
    }
  }
  for(const p of index.separate){
    const id=p.payload.row.edition_id;
    requireGeometry(!allIds.has(id)&&p.digest===fingerprint(p.payload,sha256)&&
      p.payload.kind==="research-unassigned","separate identity");
    allIds.add(id);
  }
  requireGeometry(allIds.size===69&&byBatch.has("size-m32-q32")&&byBatch.has("size-m128-q128"),"index partition");
  const sourceFiles=new Map();
  for(const [name,text] of files){
    requireGeometry(!sourceFiles.has(name),"duplicate source file");
    sourceFiles.set(name,text);
  }
  const batches=GROUPS.map(([id,m,q,categories])=>{
    const b=byBatch.get(id);
    const n=Object.values(categories).reduce((a,v)=>a+v,0);
    requireGeometry(b&&b.payload.members.length===n,"cohort count "+id);
    const rows=[...b.payload.members].sort((a,b)=>ordered(a.edition_id,b.edition_id)).map(row=>{
      const match=/^atp_2000_([a-z0-9_]+)$/u.exec(row.edition_id);
      requireGeometry(match&&Object.hasOwn(categories,row.category)&&row.signal==="review-occupancy-and-seeds"&&
        JSON.stringify(row.pair)===JSON.stringify([m,q])&&hex(row.source_sha256),"member context");
      const source=sourceFiles.get(match[1]+".md");
      requireGeometry(typeof source==="string"&&!source.includes("\r")&&
        sha256(source)===row.source_sha256,"source identity");
      requireGeometry(JSON.stringify(openingPair(source))===JSON.stringify([m,q]),"recomputed pair");
      const gates=openingGateMarkers(source);
      requireGeometry(GATES.every(g=>GATE_STATES.includes(gates[g]))&&gates.I==="plain-check"&&
        gates.D==="plain-check","source gate context");
      const d=structureLines(source);
      return {edition_id:row.edition_id,source_sha256:row.source_sha256,category:row.category,
        gates,main:roleEvidence(d.main,"main",m,sha256),q:roleEvidence(d.q,"q",q,sha256),
        other_structure_anchors:d.other.map(r=>anchor(r,sha256))};
    });
    const summary=summarize(rows);
    requireGeometry(sameObject(summary.categories,categories),"cohort category partition");
    return {id,pair:[m,q],research_size_sha256:b.digest,rows,summary,
      historical_edition_credit:0,template_component_credit:0};
  });
  const rows=batches.flatMap(b=>b.rows);
  requireGeometry(rows.length===20&&new Set(rows.map(r=>r.edition_id)).size===20,"cohort partition");
  return {schema:"opening-geometry-evidence.v1",status:"REVIEW_ONLY",private_output:"required",
    opening_index_sha256:expectedIndexSha,batches,summary:summarize(rows),
    next_review:["nominal-field-vs-observed-attendance","physical-grid-and-bye-routing",
      "seed-position-vs-actual-seeded-participant","section-advancement-and-replacement",
      "category-specific-entry-and-award-policy","versioned-ranking-and-calendar",
      "compiler-runtime-and-rights-owner-review"],
    historical_edition_credit:0,template_component_credit:0,nominal_slot_credit:0,seed_policy_credit:0};
}

export function runOpeningGeometryEvidenceTests(sha256,fingerprint,openingPair,openingGateMarkers){
  const tests=[];
  const check=(name,fn)=>{try{
    if(fn()!==true)throw Error("assertion failed");
    tests.push({name:"geometry evidence: "+name,pass:true});
  }catch(e){tests.push({name:"geometry evidence: "+name,pass:false,error:String(e)});}};
  const reject=(name,fn,reason)=>check(name,()=>{try{fn();}catch(e){return String(e).includes(reason);}return false;});
  function fixture(){
    const files=[],batches=[],separate=[];
    const wrap=payload=>({payload,digest:fingerprint(payload,sha256)});
    let serial=0;
    for(const [id,m,q,categories] of GROUPS){
      const members=[];
      for(const [category,n] of Object.entries(categories))for(let i=0;i<n;i++){
        const key="geometry_synthetic_"+serial++;
        const main=m===64?"64 pozic, 64 hráčů":m===56&&q===56?
          "64pozicový pavouk, 56 hráčů":m+" pozic, "+m+" hráčů";
        const text=[
          '<!-- tennis-profile {"coverage":"| 2000 | Synthetic | ✓ | ? | ? | ? | ✓ | ? | ? | ? | ✓* | ROZPRACOVÁNO |"} -->',
          "### D structure","- Main: "+main+", 8 nasazených pozic, bez BYE",
          "- Q: "+q+" pozic, 8 seedů, sekce, 0 BYE","- Doplňující údaj"
        ].join("\n");
        files.push([key+".md",text]);
        members.push({edition_id:"atp_2000_"+key,category,pair:[m,q],signal:"review-occupancy-and-seeds",
          source_sha256:sha256(text)});
      }
      batches.push(wrap({kind:"research-size",id,members}));
    }
    for(const [id,n] of [["size-m32-q32",36],["size-m128-q128",4]])
      batches.push(wrap({kind:"research-size",id,members:Array.from({length:n},()=>({edition_id:"control_"+serial++}))}));
    for(let i=0;i<9;i++)separate.push(wrap({kind:"research-unassigned",row:{edition_id:"separate_"+serial++}}));
    const index={schema:"opening-size-review.v1",status:"REVIEW_ONLY",edition_count:69,batches,separate,
      checks:Array(42).fill({kind:"synthetic-check"}),historical_edition_credit:0};
    return {index,files,expectedIndexSha:fingerprint(index,sha256)};
  }
  const reseal=f=>{for(const b of [...f.index.batches,...f.index.separate])b.digest=fingerprint(b.payload,sha256);
    f.expectedIndexSha=fingerprint(f.index,sha256);};
  const replaceSource=(f,fn)=>{const entry=f.files[0];entry[1]=fn(entry[1]);
    f.index.batches[0].payload.members[0].source_sha256=sha256(entry[1]);reseal(f);};
  const run=(change=()=>{})=>{const f=fixture();change(f);return auditOpeningGeometryEvidence(
    f.index,f.files,f.expectedIndexSha,sha256,fingerprint,openingPair,openingGateMarkers);};
  check("20 members, seven cohorts and zero credits",()=>{const r=run();return r.batches.length===7&&
    r.summary.members===20&&r.historical_edition_credit===0&&r.template_component_credit===0&&
    r.nominal_slot_credit===0&&r.seed_policy_credit===0;});
  check("mixed category cohort preserved",()=>sameObject(run().batches[1].summary.categories,
    {atp_international_series_gold:2,tennis_masters_series:2}));
  check("64-grid/56-field projection is not nominal or attended field",()=>{const x=run().batches[4].rows[0].main;
    return x.printed_leading_size===64&&x.pair_projection===56&&
      x.projection_relation==="explicit-grid-to-field-wording"&&x.nominal_field_state==="unresolved"&&
      x.actual_attendance_state==="unresolved";});
  check("position wording remains independent of seed-count policy",()=>{const x=run().batches[0].rows[0].main;
    return x.markers.seed_position_wording==="present-wording"&&x.seed_policy_state==="unresolved";});
  check("zero-BYE wording is not bye policy",()=>{const x=run().batches[0].rows[0].q;
    return x.markers.zero_bye_wording==="present-wording"&&x.bye_policy_state==="unresolved";});
  check("missing BYE marker is not zero",()=>{const x=run(f=>replaceSource(f,t=>t.replace(", bez BYE",""))).batches[0].rows[0].main;
    return x.markers.bye_wording==="not-captured"&&x.markers.zero_bye_wording==="not-captured"&&x.bye_policy_state==="unresolved";});
  check("anchors refer to original physical line; no raw wording",()=>{const f=fixture(),x=run().batches[0].rows[0];
    return x.main.anchor.line_start===3&&x.main.anchor.sha256===sha256(f.files[0][1].split("\n")[2])&&
      !JSON.stringify(x).includes("nasazených pozic");});
  check("additional D lines do not count as role evidence",()=>{const r=run(f=>replaceSource(f,t=>t.replace("Doplňující údaj","rekonstrukce náhrad")));
    return r.batches[0].rows[0].other_structure_anchors.length===1&&r.batches[0].rows[0].main.markers.uncertainty_wording==="not-captured";});
  check("source file reordering immaterial",()=>fingerprint(run(f=>f.files.reverse()),sha256)===fingerprint(run(),sha256));
  check("uncertainty captured as lexical only",()=>{const x=run(f=>replaceSource(f,t=>t.replace("bez BYE","bez BYE, nejasné"))).batches[0].rows[0].main;
    return x.markers.uncertainty_wording==="present-wording"&&x.actual_attendance_state==="unresolved";});
  reject("wrong index pin",()=>run(f=>f.expectedIndexSha=sha256("changed")),"opening index identity");
  reject("wrong batch count with resealed index",()=>run(f=>{f.index.batches[0].payload.members.pop();reseal(f);}),"index partition");
  reject("duplicate across cohorts",()=>run(f=>{f.index.batches[1].payload.members[0].edition_id=f.index.batches[0].payload.members[0].edition_id;reseal(f);}),"duplicate index member");
  reject("wrong source bytes",()=>run(f=>f.files[0][1]+="x"),"source identity");
  reject("missing source",()=>run(f=>f.files.shift()),"source identity");
  reject("duplicate source",()=>run(f=>f.files.push(f.files[0])),"duplicate source file");
  reject("wrong category partition",()=>run(f=>{f.index.batches[1].payload.members[0].category="tennis_masters_series";reseal(f);}),"cohort category partition");
  reject("wrong geometry despite matching hash",()=>run(f=>replaceSource(f,t=>t.replace("Q: 16","Q: 24"))),"recomputed pair");
  reject("incorrect signal",()=>run(f=>{f.index.batches[0].payload.members[0].signal="paired_counts";reseal(f);}),"member context");
  reject("nonadjacent role lines",()=>run(f=>replaceSource(f,t=>t.replace("\n- Q","\n- note\n- Q"))),"distinct adjacent Main/Q lines");
  reject("unresolved D field",()=>run(f=>replaceSource(f,t=>t.replace("| ✓ | ? | ? | ? | ✓ |","| ✓ | ? | ? | ? | ? |"))),"recomputed pair");
  return {passed:tests.filter(t=>t.pass).length,total:tests.length,tests};
}
