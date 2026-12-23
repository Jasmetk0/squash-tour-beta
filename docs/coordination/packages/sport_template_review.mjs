#!/usr/bin/env node
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";

// BEGIN portable core
// Offline review packet planning only. No package writes or approval authority.
// All digests are SHA-256 of exact upstream artifacts; the caller must verify them.
const SCHEMA = "sport-template-review.v1";
const COMPONENTS = ["award", "calendar", "compiler", "entry", "format", "ranking", "seeding"];
const MAX_YEAR = 9999;
function fail(message) { throw new Error(message); }
function object(value, keys, label) {
  if (value === null || typeof value !== "object") fail(label + ": fields");
  if (Array.isArray(value)) fail(label + ": fields");
  if (Object.keys(value).length !== keys.length) fail(label + ": fields");
  if (!keys.every(key=>Object.hasOwn(value,key))) fail(label + ": fields");
  return value;
}
function array(value, label) {
  if (!Array.isArray(value)) fail(label + ": array required");
  return value;
}
function identifier(value, label) {
  if (typeof value !== "string" || !/^[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,159}$/.test(value))
    fail(label + ": invalid id");
  return value;
}
function digest(value, label) {
  if (typeof value !== "string" || !/^[0-9a-f]{64}$/.test(value))
    fail(label + ": SHA-256 required");
  return value;
}
function year(value, label) {
  if (!Number.isInteger(value)) fail(label + ": invalid year");
  if (value < 1 || value > MAX_YEAR) fail(label + ": invalid year");
  return value;
}
function unique(map, key, value, label) {
  if (map.has(key)) fail(label + ": duplicate " + key);
  map.set(key, value);
}
function byId(a,b) { return a < b ? -1 : a > b ? 1 : 0; }
function canonical(value) {
  // Output packets use only validated ASCII strings, finite safe integers, arrays and objects.
  if (typeof value === "string" || Number.isSafeInteger(value)) return JSON.stringify(value);
  if (Array.isArray(value)) return "[" + value.map(canonical).join(",") + "]";
  if (value && typeof value === "object")
    return "{" + Object.keys(value).sort(byId).map(k => JSON.stringify(k) + ":" + canonical(value[k])).join(",") + "}";
  return fail("non-canonical value");
}
function fingerprint(value, sha256) {
  return digest(sha256(canonical(value)), "computed digest");
}
function refKey(id, version) { return JSON.stringify([id, version]); }
function packet(kind, body, sha256) {
  const payload = {schema: SCHEMA, kind, ...body};
  return {digest: fingerprint(payload, sha256), payload};
}
function readScope(input) {
  object(input.scope, ["id", "first_year", "last_year"], "scope");
  const scope = {
    id: identifier(input.scope.id, "scope"),
    first_year: year(input.scope.first_year, "scope.first_year"),
    last_year: year(input.scope.last_year, "scope.last_year"),
  };
  if (scope.last_year < scope.first_year) fail("scope: reversed interval");
  return scope;
}
function readRoster(input, scope, sha256) {
  const roster = new Map(), years = new Map();
  for (const raw of array(input.expected_editions, "expected_editions")) {
    object(raw, ["id", "year"], "roster row");
    const id = identifier(raw.id, "edition id"), y = year(raw.year, "edition year");
    if (y < scope.first_year || y > scope.last_year) fail("roster: out of scope " + id);
    unique(roster, id, {id, year:y}, "roster");
    if (!years.has(y)) years.set(y, []);
    years.get(y).push(id);
  }
  for (let y=scope.first_year;y<=scope.last_year;y++)
    if (!years.has(y)) fail("roster: missing year " + y);
  const rosterRows = [...roster.values()].sort((a,b)=>a.year-b.year || byId(a.id,b.id));
  const rosterDigest = fingerprint({schema:SCHEMA,scope,editions:rosterRows}, sha256);
  return {roster, years, rosterDigest};
}
function readTemplates(input) {
  const templates = new Map();
  for (const raw of array(input.templates, "templates")) {
    object(raw, ["id","version","template_sha256","components"], "template");
    object(raw.components, COMPONENTS, "template components");
    const id = identifier(raw.id,"template id"), version = identifier(raw.version,"template version");
    const components = Object.fromEntries(COMPONENTS.map(k=>[k,digest(raw.components[k],"component "+k)]));
    unique(templates, refKey(id,version), {id,version,template_sha256:digest(raw.template_sha256,"template"),components}, "template");
  }
  return templates;
}
function readExceptions(raw) {
  const exceptions = new Map();
  for (const ex of array(raw.exceptions,"exceptions")) {
    object(ex,["id","change_sha256","evidence_sha256"],"exception");
    const exId = identifier(ex.id,"exception id");
    unique(exceptions,exId,{id:exId,change_sha256:digest(ex.change_sha256,"exception change"),evidence_sha256:digest(ex.evidence_sha256,"exception evidence")},"exception");
  }
  return [...exceptions.values()].sort((a,b)=>byId(a.id,b.id));
}
function addCandidate(raw, edition, evidence, index) {
  const {templates, groups} = index;
  const {id} = edition;
  object(raw, ["edition_id","state","evidence_sha256","template_id","template_version","binding_sha256","exceptions"], "candidate binding");
  const key = refKey(identifier(raw.template_id,"binding template"),identifier(raw.template_version,"binding version"));
  if (!templates.has(key)) fail("binding: unknown template/version " + id);
  const exceptions = readExceptions(raw);
  const row = {...edition, evidence_sha256:evidence,
    binding_sha256:digest(raw.binding_sha256,"edition binding"), exceptions};
  if (!groups.has(key)) groups.set(key,[]);
  groups.get(key).push(row);
}
function unresolvedBinding(raw, edition, evidence) {
  const {id} = edition;
  object(raw,["edition_id","state","evidence_sha256","reason_codes"],"non-candidate binding");
  const reasons = new Set(array(raw.reason_codes,"reason_codes").map(x=>identifier(x,"reason code")));
  if (reasons.size === 0 || reasons.size !== raw.reason_codes.length) fail("binding: empty or duplicate reason " + id);
  return {...edition,state:raw.state,evidence_sha256:evidence,reason_codes:[...reasons].sort(byId)};
}
function indexBindings(input, roster, templates) {
  const bindings = new Map(), groups = new Map(), unresolved = [];
  for (const raw of array(input.bindings, "bindings")) {
    if (!raw || typeof raw !== "object") fail("binding row");
    const id = identifier(raw.edition_id,"binding id");
    if (!roster.has(id)) fail("binding: unknown edition " + id);
    const evidence = digest(raw.evidence_sha256,"binding evidence");
    unique(bindings, id, raw.state, "binding");
    const edition = roster.get(id);
    if (raw.state === "review_candidate") {
      addCandidate(raw, edition, evidence, {templates, groups});
    } else if (raw.state === "blocked" || raw.state === "not_held") {
      unresolved.push(unresolvedBinding(raw, edition, evidence));
    } else fail("binding: unknown state " + id);
  }
  for (const id of roster.keys()) if (!bindings.has(id)) fail("binding: missing edition " + id);
  unresolved.sort(editionOrder);
  return {bindings, groups, unresolved};
}
function editionOrder(a,b) { return a.year-b.year || byId(a.id,b.id); }
function exceptionsFor(base, rows, sha256) {
  const {scope, roster_sha256} = base.payload;
  return rows.flatMap(row => row.exceptions.map(exception =>
    packet("exception", {scope, roster_sha256, template_packet_sha256:base.digest,
      edition_id:row.id, edition_year:row.year, binding_sha256:row.binding_sha256, exception}, sha256)));
}
function reviewPackets(header, groups, templates, sha256) {
  const templatePackets = [], exceptionPackets = [];
  for (const key of [...groups.keys()].sort(byId)) {
    const rows = groups.get(key).sort(editionOrder);
    const base = packet("template",{...header,template:templates.get(key),editions:rows},sha256);
    templatePackets.push(base);
    for (const item of exceptionsFor(base, rows, sha256)) exceptionPackets.push(item);
  }
  return {templatePackets, exceptionPackets};
}
function annualCoverage(years, bindings) {
  return [...years.entries()].sort((a,b)=>a[0]-b[0]).map(([y,ids])=>{
    const states=ids.map(id=>bindings.get(id));
    return {year:y,expected:ids.length,review_candidate:states.filter(x=>x==="review_candidate").length,
      blocked:states.filter(x=>x==="blocked").length,not_held:states.filter(x=>x==="not_held").length};
  });
}
function buildReviewPlan(input, sha256) {
  object(input, ["scope", "expected_editions", "templates", "bindings"], "input");
  const scope = readScope(input);
  const {roster, years, rosterDigest} = readRoster(input, scope, sha256);
  const templates = readTemplates(input);
  const {bindings, groups, unresolved} = indexBindings(input, roster, templates);
  const header = {scope, roster_sha256:rosterDigest};
  const {templatePackets, exceptionPackets} = reviewPackets(header, groups, templates, sha256);
  return {schema:SCHEMA, status:"REVIEW_METADATA_ONLY", ...header,
    coverage:annualCoverage(years, bindings), template_packets:templatePackets,
    exception_packets:exceptionPackets, unresolved};
}

// Only compares content references. It does NOT authenticate a decision, authorize a
// package, decide eligibility, validate source rights, or enforce runtime access.
function compareReviewReferences(plan, references) {
  const expected = new Map([...plan.template_packets,...plan.exception_packets].map(p=>[p.payload.kind+":"+p.digest,{kind:p.payload.kind,digest:p.digest}]));
  const supplied = new Map();
  for (const ref of array(references,"references")) {
    object(ref,["kind","digest"],"reference");
    if (ref.kind!=="template" && ref.kind!=="exception") fail("reference: unknown kind");
    const hash=digest(ref.digest,"reference digest"), key=ref.kind+":"+hash;
    unique(supplied,key,{kind:ref.kind,digest:hash},"reference");
  }
  const ordered = values => values.sort((a,b)=>byId(a.kind+":"+a.digest,b.kind+":"+b.digest));
  return {status:"REFERENCE_COMPARISON_ONLY",
    matching:ordered([...supplied].filter(([k])=>expected.has(k)).map(([,v])=>v)),
    stale_or_unknown:ordered([...supplied].filter(([k])=>!expected.has(k)).map(([,v])=>v)),
    missing:ordered([...expected].filter(([k])=>!supplied.has(k)).map(([,v])=>v))};
}

// JSON.parse alone silently accepts duplicate object member names. Validate the
// lexical structure before using the decoded value so another reader cannot
// select a different digest or version. JSON.parse handles syntax and escapes.
function parseReviewJson(text) {
  const decoded=JSON.parse(text);
  let i=0;
  const ws=()=>{ while(i<text.length && /[ \r\n\t]/.test(text[i])) i++; };
  function string() {
    const start=i++;
    while(i<text.length) {
      const c=text[i++];
      if(c==="\\") i++;
      else if(c==='"') return JSON.parse(text.slice(start,i));
    }
    fail("invalid string");
  }
  function members(depth) {
    const keys = new Set();
    i++;
    ws();
    if (text[i] === "}") { i++; return; }
    do {
      ws();
      const key = string();
      if (keys.has(key)) fail("JSON: duplicate key " + key);
      keys.add(key);
      ws();
      i++; // colon already checked by JSON.parse
      visit(depth + 1);
      ws();
    } while (text[i++] !== "}");
  }
  function elements(depth) {
    i++;
    ws();
    if (text[i] === "]") { i++; return; }
    do {
      visit(depth + 1);
      ws();
    } while (text[i++] !== "]");
  }
  function visit(depth) {
    if (depth > 32) fail("JSON: excessive depth");
    ws();
    if (text[i] === "{") return members(depth);
    if (text[i] === "[") return elements(depth);
    if (text[i] === '"') return string();
    while (i < text.length && !/[\s,}\]]/.test(text[i])) i++;
  }
  visit(0);
  return decoded;
}

// Read-only adapter for the existing reference inventories. This deliberately
// produces no historical edition payloads or candidate approvals, only aggregate counts.
function addSeries(index, y, id, label) {
  if (!index.has(y)) index.set(y, new Set());
  const set = index.get(y);
  if (set.has(id)) fail(label);
  set.add(id);
}
function addDatedAtp(e, y, datedByYear, record) {
  const id = identifier(e.source_entity_id, "ATP occurrence id");
  const series = identifier(e.payload.series_id, "ATP series id");
  if (id !== "atp_"+y+"_"+series) fail("ATP: occurrence identity mismatch");
  addSeries(datedByYear, y, series, "ATP: duplicate dated series");
  record(id, y, false);
}
function addAtpCoverage(coverage, dated, y, record) {
  if (!coverage || !dated) fail("ATP: missing coverage or dated rows");
  const cancelled = array(coverage.known_not_held_series_ids, "ATP known-not-held");
  const undated = array(coverage.undated_series_ids, "ATP undated");
  if (undated.length) fail("ATP: unresolved undated coverage, update adapter before acceptance");
  if (dated.size !== coverage.dated_series_count || dated.size + cancelled.length !== coverage.roster_series_count)
    fail("ATP: coverage count mismatch");
  for (const id of cancelled) {
    identifier(id, "ATP not-held series id");
    if (dated.has(id)) fail("ATP: dated and not-held overlap");
    record("atp_"+y+"_"+id, y, true);
  }
}
function inScope(y, scope) { return y >= scope.first_year && y <= scope.last_year; }
function collectAtp(atp, scope, record) {
  const datedByYear = new Map(), coverageByYear = new Map();
  for (const e of array(atp.entities, "ATP entities")) {
    if (!e?.payload) fail("ATP: missing payload");
    const y = year(e.payload.atp_season_year, "ATP source year");
    if (!inScope(y, scope)) continue;
    if (e.entity_kind === "tennis.calendar.occurrence.reference.v1") {
      addDatedAtp(e, y, datedByYear, record);
    } else if (e.entity_kind === "tennis.calendar.coverage.reference.v1") {
      unique(coverageByYear, y, e.payload, "ATP coverage");
    } else fail("ATP: unexpected entity kind");
  }
  for (let y=scope.first_year; y<=scope.last_year; y++)
    addAtpCoverage(coverageByYear.get(y), datedByYear.get(y), y, record);
}
function slamSeries(slam) {
  const series = new Set(array(slam.series, "GS series").map(s=>identifier(s.series_id, "GS series id")));
  if (series.size !== 4 || slam.series.length !== 4) fail("GS: four distinct series required");
  if (slam.schema_version !== "grand_slam_source_evidence.v1") fail("GS: unexpected schema");
  return series;
}
function collectSlams(slam, scope, record) {
  const series = slamSeries(slam);
  const states = {played:0, cancelled:0, unreviewed:0};
  const byYear = new Map();
  for (const e of array(slam.inventory, "GS inventory")) {
    const y = year(e.year, "GS year");
    if (!inScope(y, scope)) continue;
    if (!series.has(e.series_id) || e.occurrence_id !== "atp_"+y+"_"+e.series_id)
      fail("GS: occurrence identity mismatch");
    if (typeof e.status !== "string" || !Object.hasOwn(states, e.status)) fail("GS: unknown status");
    addSeries(byYear, y, e.series_id, "GS: duplicate series");
    states[e.status]++;
    record(e.occurrence_id, y, e.status === "cancelled");
  }
  for (let y=scope.first_year; y<=scope.last_year; y++)
    if (byYear.get(y)?.size !== 4) fail("GS: incomplete year");
  return states;
}
function diagnosticRow(input, evidence) {
  return (id, year, notHeld) => {
    input.expected_editions.push({id, year});
    input.bindings.push({
      edition_id:id, state:notHeld ? "not_held" : "blocked", evidence_sha256:evidence,
      reason_codes:[notHeld ? "pinned-source-not-held" : "no-reviewed-resolved-binding"],
    });
  };
}
function auditAtpRoster(atpText, slamText, sha256) {
  const atp=parseReviewJson(atpText), slam=parseReviewJson(slamText);
  const scope={id:"diagnostic:atp-2000-2026-pinned-roster",first_year:2000,last_year:2026};
  const hashes=[digest(sha256(atpText),"ATP source text"),digest(sha256(slamText),"GS source text")];
  const input={scope,expected_editions:[],templates:[],bindings:[]};
  collectAtp(atp, scope, diagnosticRow(input, hashes[0]));
  const atpNotHeld = input.bindings.filter(row => row.state === "not_held").length;
  const atpDated = input.bindings.length - atpNotHeld;
  const states = collectSlams(slam, scope, diagnosticRow(input, hashes[1]));
  const count = {atpDated, atpNotHeld, gsPlayedOrUnknown:states.played+states.unreviewed, gsCancelled:states.cancelled};
  const plan=buildReviewPlan(input,sha256);
  const totals=plan.coverage.reduce((acc,row)=>{
    for(const key of ["expected","review_candidate","blocked","not_held"])acc[key]+=row[key];
    return acc;
  },{expected:0,review_candidate:0,blocked:0,not_held:0});
  return {status:"PINNED_ROSTER_DIAGNOSTIC_ONLY",source_text_sha256:hashes,scope,counts:count,gs_statuses:states,
    roster_sha256:plan.roster_sha256,totals,coverage:plan.coverage,template_packet_count:plan.template_packets.length,
    exception_packet_count:plan.exception_packets.length};
}
// END portable core
// BEGIN portable tests
function runSelfTests(sha256) {
  const tests=[];
  const check=(name,fn)=>{try { if(fn()!==true) throw Error("assertion failed");tests.push({name,pass:true}); }catch(e){tests.push({name,pass:false,error:String(e)});}};
  const reject=(name,fn,pattern)=>check(name,()=>{try{fn();}catch(e){return String(e).includes(pattern);}return false;});
  const copy=JSON.parse.bind(JSON);
  const clone=x=>copy(JSON.stringify(x));
  const h=x=>sha256("synthetic:"+x);
  function fixture() {
    const t=(id,version)=>({id,version,template_sha256:h(id+version),components:Object.fromEntries(COMPONENTS.map(k=>[k,h(k+version)]))});
    const bind=(id,version,exceptions=[])=>({edition_id:id,state:"review_candidate",evidence_sha256:h("e:"+id),template_id:"synthetic:ko",template_version:version,binding_sha256:h("b:"+id),exceptions});
    const ex={id:"synthetic:local-rule",change_sha256:h("exception"),evidence_sha256:h("exception-evidence")};
    return {scope:{id:"synthetic:pilot",first_year:2090,last_year:2091},
      expected_editions:[{id:"synthetic:a",year:2090},{id:"synthetic:b",year:2090},{id:"synthetic:c",year:2091},{id:"synthetic:d",year:2091},{id:"synthetic:e",year:2091}],
      templates:[t("synthetic:ko","v1"),t("synthetic:ko","v2")],
      bindings:[bind("synthetic:a","v1"),bind("synthetic:b","v1",[ex]),bind("synthetic:c","v2"),
        {edition_id:"synthetic:d",state:"blocked",evidence_sha256:h("d"),reason_codes:["missing-source"]},
        {edition_id:"synthetic:e",state:"not_held",evidence_sha256:h("e"),reason_codes:["documented-cancellation"]}]};
  }
  const plan=()=>buildReviewPlan(fixture(),sha256);
  const alter=fn=>{const f=fixture();fn(f);return buildReviewPlan(f,sha256);};
  const base=plan();
  const refs=p=>[...p.template_packets,...p.exception_packets].map(x=>({kind:x.payload.kind,digest:x.digest}));
  const first=p=>p.template_packets.find(x=>x.payload.template.version==="v1");
  const second=p=>p.template_packets.find(x=>x.payload.template.version==="v2");
  const compared=(p,rs)=>compareReviewReferences(p,rs);
  check("sha256 known empty vector",()=>sha256("")==="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
  check("sha256 known abc vector",()=>sha256("abc")==="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  check("sha256 multiblock vector",()=>sha256("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq")==="248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
  check("exact edition partition",()=>base.template_packets.length===2 && first(base).payload.editions.length===2 && second(base).payload.editions.length===1 && base.unresolved.length===2);
  check("review-only states",()=>base.status==="REVIEW_METADATA_ONLY" && base.coverage[1].expected===3 && base.coverage[1].blocked===1 && base.coverage[1].not_held===1);
  check("exception separate",()=>base.exception_packets.length===1 && base.exception_packets[0].payload.template_packet_sha256===first(base).digest && base.exception_packets[0].payload.edition_id==="synthetic:b");
  check("hash recomputation",()=>[...base.template_packets,...base.exception_packets].every(p=>sha256(canonical(p.payload))===p.digest));
  check("permuted input stable",()=>JSON.stringify(alter(f=>{f.templates.reverse();f.bindings.reverse();f.expected_editions.reverse();}))===JSON.stringify(base));
  check("component order stable",()=>JSON.stringify(alter(f=>{f.templates[0].components=Object.fromEntries(Object.entries(f.templates[0].components).reverse());}))===JSON.stringify(base));
  check("exceptions order stable",()=>{const f=fixture();f.bindings[1].exceptions.push({id:"synthetic:second",change_sha256:h("second"),evidence_sha256:h("second-e")});const a=buildReviewPlan(f,sha256);f.bindings[1].exceptions.reverse();return JSON.stringify(a)===JSON.stringify(buildReviewPlan(f,sha256));});
  check("detached from caller mutation",()=>{const f=fixture();const p=buildReviewPlan(f,sha256);f.templates[0].components.format=h("changed");f.bindings[1].exceptions[0].change_sha256=h("changed");return JSON.stringify(p)===JSON.stringify(base);});
  check("changed template digest invalidates only dependent group",()=>{const p=alter(f=>f.templates[0].template_sha256=h("new"));return first(p).digest!==first(base).digest&&second(p).digest===second(base).digest&&p.exception_packets[0].digest!==base.exception_packets[0].digest;});
  for(const name of COMPONENTS)check("component invalidation:"+name,()=>first(alter(f=>f.templates[0].components[name]=h("new-"+name))).digest!==first(base).digest);
  check("changed template version invalidates",()=>first(base).digest!==alter(f=>{f.templates[0].version="v3";for(const b of f.bindings)if(b.template_version==="v1")b.template_version="v3";}).template_packets.find(p=>p.payload.template.version==="v3").digest);
  check("binding mutation invalidates",()=>first(alter(f=>f.bindings[0].binding_sha256=h("new-binding"))).digest!==first(base).digest);
  check("evidence mutation invalidates",()=>first(alter(f=>f.bindings[0].evidence_sha256=h("new-evidence"))).digest!==first(base).digest);
  check("exception mutation invalidates both refs",()=>{const p=alter(f=>f.bindings[1].exceptions[0].change_sha256=h("new-ex"));return first(p).digest!==first(base).digest&&p.exception_packets[0].digest!==base.exception_packets[0].digest;});
  check("removing exception invalidates previous packet",()=>{const p=alter(f=>f.bindings[1].exceptions=[]);return first(p).digest!==first(base).digest&&p.exception_packets.length===0;});
  check("scope roster expansion invalidates all old packets",()=>{const p=alter(f=>{f.expected_editions.push({id:"synthetic:z",year:2090});f.bindings.push({edition_id:"synthetic:z",state:"blocked",evidence_sha256:h("z"),reason_codes:["missing"]});});return p.roster_sha256!==base.roster_sha256&&compared(p,refs(base)).matching.length===0;});
  check("different scope id invalidates",()=>compared(alter(f=>f.scope.id="synthetic:different"),refs(base)).matching.length===0);
  check("edition moved between versions",()=>{const p=alter(f=>f.bindings[0].template_version="v2");return first(p).payload.editions.length===1&&second(p).payload.editions.length===2&&compared(p,refs(base)).matching.length===0;});
  check("blocked edition becomes candidate only with explicit row",()=>{const p=alter(f=>f.bindings[3]={...f.bindings[2],edition_id:"synthetic:d",binding_sha256:h("d")});return p.unresolved.length===1&&second(p).payload.editions.length===2;});
  check("all references match but no approval",()=>{const r=compared(base,refs(base));return r.status==="REFERENCE_COMPARISON_ONLY"&&r.matching.length===3&&r.missing.length===0&&r.stale_or_unknown.length===0;});
  check("template reference cannot replace exception",()=>{const r=compared(base,refs(base).filter(x=>x.kind==="template"));return r.missing.length===1&&r.missing[0].kind==="exception";});
  check("exception reference cannot replace template",()=>compared(base,refs(base).filter(x=>x.kind==="exception")).missing.length===2);
  check("unknown reference remains unmatched",()=>compared(base,[{kind:"template",digest:h("unknown")}]).stale_or_unknown.length===1);
  check("changed packet references stale",()=>{const p=alter(f=>f.bindings[0].binding_sha256=h("other"));const r=compared(p,refs(base));return r.matching.length===1&&r.missing.length===2&&r.stale_or_unknown.length===2;});
  reject("duplicate template version",()=>alter(f=>f.templates.push(clone(f.templates[0]))),"template: duplicate");
  reject("duplicate conflicting template version",()=>alter(f=>f.templates.push({...clone(f.templates[0]),template_sha256:h("conflict")})),"template: duplicate");
  reject("duplicate roster",()=>alter(f=>f.expected_editions.push(clone(f.expected_editions[0]))),"roster: duplicate");
  reject("duplicate binding",()=>alter(f=>f.bindings.push(clone(f.bindings[0]))),"binding: duplicate");
  reject("missing binding",()=>alter(f=>f.bindings.pop()),"binding: missing edition");
  reject("unknown binding",()=>alter(f=>f.bindings[0].edition_id="synthetic:unknown"),"unknown edition");
  reject("unknown version",()=>alter(f=>f.bindings[0].template_version="v100"),"unknown template/version");
  reject("missing year",()=>alter(f=>f.scope.last_year=2092),"missing year");
  reject("out of range year",()=>alter(f=>f.expected_editions[0].year=2089),"out of scope");
  reject("reversed year",()=>alter(f=>f.scope.first_year=2092),"reversed interval");
  reject("invalid edition id",()=>alter(f=>f.expected_editions[0].id="bad id"),"invalid id");
  reject("invalid evidence hash",()=>alter(f=>f.bindings[0].evidence_sha256="unknown"),"SHA-256 required");
  reject("invalid dependency hash",()=>alter(f=>f.templates[0].components.ranking=""),"SHA-256 required");
  reject("missing seeding component",()=>alter(f=>delete f.templates[0].components.seeding),"template components: fields");
  reject("extra template field",()=>alter(f=>f.templates[0].approval=true),"template: fields");
  reject("extra binding field",()=>alter(f=>f.bindings[0].approved=true),"candidate binding: fields");
  reject("unknown state never treated as cancelled",()=>alter(f=>f.bindings[4].state="unknown"),"unknown state");
  reject("no reason for cancellation",()=>alter(f=>f.bindings[4].reason_codes=[]),"empty or duplicate reason");
  reject("duplicate exception",()=>alter(f=>f.bindings[1].exceptions.push(clone(f.bindings[1].exceptions[0]))),"exception: duplicate");
  reject("exception unspecified evidence",()=>alter(f=>delete f.bindings[1].exceptions[0].evidence_sha256),"exception: fields");
  reject("duplicate receipt reference",()=>compared(base,[refs(base)[0],refs(base)[0]]),"reference: duplicate");
  reject("fake approved receipt field",()=>compared(base,[{...refs(base)[0],approved:true}]),"reference: fields");
  reject("invalid ref kind",()=>compared(base,[{kind:"approval",digest:h("x")}]),"unknown kind");
  check("JSON reader roundtrip",()=>JSON.stringify(parseReviewJson(JSON.stringify(fixture())))===JSON.stringify(fixture()));
  reject("JSON duplicate member",()=>parseReviewJson('{"id":"a","id":"b"}'),"duplicate key");
  reject("JSON nested escaped duplicate",()=>parseReviewJson('{"a":[{"id":1,"\\u0069d":2}]}'),"duplicate key");
  reject("JSON malformed",()=>parseReviewJson('{"id":}'),"SyntaxError");
  function rosterFixture(){const a={entities:[]},g={schema_version:"grand_slam_source_evidence.v1",series:[0,1,2,3].map(i=>({series_id:"synthetic-gs-"+i})),inventory:[]};for(let y=2000;y<=2026;y++){a.entities.push({entity_kind:"tennis.calendar.occurrence.reference.v1",source_entity_id:"atp_"+y+"_synthetic",payload:{atp_season_year:y,series_id:"synthetic"}},{entity_kind:"tennis.calendar.coverage.reference.v1",payload:{atp_season_year:y,known_not_held_series_ids:[],undated_series_ids:[],dated_series_count:1,roster_series_count:1}});for(const s of g.series)g.inventory.push({year:y,series_id:s.series_id,occurrence_id:"atp_"+y+"_"+s.series_id,status:"played"});}return [a,g];}
  const audit=(fn=()=>{})=>{const [a,g]=rosterFixture();fn(a,g);return auditAtpRoster(JSON.stringify(a),JSON.stringify(g),sha256);};
  check("roster adapter 27-year exact aggregate",()=>{const p=audit();return p.coverage.length===27&&p.totals.expected===135&&p.totals.blocked===135&&p.template_packet_count===0;});
  check("roster diagnostic holds unknown GS",()=>{const p=audit((a,g)=>g.inventory[0].status="unreviewed");return p.gs_statuses.unreviewed===1&&p.totals.blocked===135;});
  reject("roster missing Slam slot",()=>audit((a,g)=>g.inventory.pop()),"incomplete year");
  reject("roster duplicate Slam slot",()=>audit((a,g)=>g.inventory.push(clone(g.inventory[0]))),"duplicate series");
  reject("roster ATP coverage conflict",()=>audit(a=>a.entities[1].payload.roster_series_count=3),"coverage count mismatch");
  reject("roster ATP wrong stable identity",()=>audit(a=>a.entities[0].source_entity_id="wrong"),"occurrence identity mismatch");
  reject("roster unknown Slam status",()=>audit((a,g)=>g.inventory[0].status="future"),"unknown status");
  reject("GS status must be a scalar string",()=>audit((a,g)=>g.inventory[0].status=["cancelled"]),"unknown status");
  reject("GS played status cannot be wrapped",()=>audit((a,g)=>g.inventory[0].status=["played"]),"unknown status");
  reject("duplicate escaped name in nested array",()=>parseReviewJson('[{"x":[],"\\u0078":{}}]'),"duplicate key");
  reject("ATP cancelled overlap",()=>audit(a=>{
    const row=a.entities[1].payload;
    row.known_not_held_series_ids=["synthetic"];
    row.roster_series_count=2;
  }),"dated and not-held overlap");
  // Scale test verifies grouping/partition only, not a real ATP census.
  check("27-year 1728 synthetic editions",()=>{
    const f=fixture();f.scope={id:"synthetic:27-season",first_year:2090,last_year:2116};f.expected_editions=[];f.bindings=[];
    for(let y=2090;y<=2116;y++)for(let i=0;i<64;i++){
      const id="synthetic:"+y+":"+i;f.expected_editions.push({id,year:y});
      f.bindings.push({edition_id:id,state:"review_candidate",template_id:"synthetic:ko",template_version:i%2?"v1":"v2",binding_sha256:h("binding:"+id),evidence_sha256:h("evidence:"+id),exceptions:[]});
    }
    const p=buildReviewPlan(f,sha256);
    return p.coverage.length===27&&p.coverage.every(x=>x.expected===64&&x.review_candidate===64)&&p.template_packets.length===2&&p.template_packets.every(x=>x.payload.editions.length===864)&&p.exception_packets.length===0;
  });
  return {passed:tests.filter(t=>t.pass).length,total:tests.length,tests};
}
// END portable tests

const sha256 = value => createHash("sha256").update(value, "utf8").digest("hex");
const read = path => readFileSync(path,"utf8");
const [mode, ...args] = process.argv.slice(2);
try {
  let result;
  if (mode==="--self-test" && !args.length) {
    result=runSelfTests(sha256);
    if(result.passed!==result.total)process.exitCode=1;
  } else if(mode==="plan" && args.length===1) {
    result=buildReviewPlan(parseReviewJson(read(args[0])),sha256);
  } else if(mode==="compare" && args.length===2) {
    const plan=buildReviewPlan(parseReviewJson(read(args[0])),sha256);
    result=compareReviewReferences(plan,parseReviewJson(read(args[1])));
    if(result.missing.length||result.stale_or_unknown.length)process.exitCode=1;
  } else if(mode==="audit-atp-roster" && args.length===2) {
    result=auditAtpRoster(read(args[0]),read(args[1]),sha256);
  } else {
    throw new Error("Usage: node sport_template_review.mjs --self-test | plan INPUT.json | compare INPUT.json REFERENCES.json | audit-atp-roster ATP_CALENDAR.json GS_CALENDAR_EVIDENCE.json");
  }
  console.log(JSON.stringify(result,null,2));
} catch(error) {
  console.error(String(error));
  process.exitCode=2;
}
