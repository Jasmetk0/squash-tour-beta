#!/usr/bin/env node
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { auditOpeningSourceEvidence, runOpeningSourceEvidenceTests } from "./opening_source_evidence.mjs";
import { auditOpeningGeometryEvidence, runOpeningGeometryEvidenceTests } from "./opening_geometry_evidence.mjs";
import { auditAtpParentRoster, verifyAtpParentRosterOverlay, runAtpParentRosterEvidenceTests } from "./atp_parent_roster_evidence.mjs";
import { buildW52ReferenceReview, runW52ReferenceReviewTests } from "./w52_reference_review.mjs";
import { buildSlamSourceComponents, runSlamSourceComponentTests } from "./slam_source_components.mjs";

// BEGIN portable core
// Offline review packet planning only. No package writes or approval authority.
// All digests are SHA-256 of exact upstream artifacts; the caller must verify them.
const SCHEMA = "sport-template-review.v1";
const COMPONENTS = ["award", "calendar", "compiler", "entry", "format", "ranking", "seeding"];
const MAX_YEAR = 9999;
function fail(message) { throw new Error(message); }
function object(value, keys, label) {
  if (!value || typeof value !== "object" || Array.isArray(value) ||
      Object.keys(value).length !== keys.length ||
      !keys.every(key=>Object.prototype.hasOwnProperty.call(value,key))) fail(label + ": fields");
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
  if (!Number.isInteger(value) || value < 1 || value > MAX_YEAR) fail(label + ": invalid year");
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
function buildReviewPlan(input, sha256) {
  object(input, ["scope", "expected_editions", "templates", "bindings"], "input");
  object(input.scope, ["id", "first_year", "last_year"], "scope");
  const scope = {
    id: identifier(input.scope.id, "scope"),
    first_year: year(input.scope.first_year, "scope.first_year"),
    last_year: year(input.scope.last_year, "scope.last_year"),
  };
  if (scope.last_year < scope.first_year) fail("scope: reversed interval");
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

  const templates = new Map();
  for (const raw of array(input.templates, "templates")) {
    object(raw, ["id","version","template_sha256","components"], "template");
    object(raw.components, COMPONENTS, "template components");
    const id = identifier(raw.id,"template id"), version = identifier(raw.version,"template version");
    const components = Object.fromEntries(COMPONENTS.map(k=>[k,digest(raw.components[k],"component "+k)]));
    unique(templates, refKey(id,version), {id,version,template_sha256:digest(raw.template_sha256,"template"),components}, "template");
  }

  const bindings = new Map(), groups = new Map(), unresolved = [];
  for (const raw of array(input.bindings, "bindings")) {
    if (!raw || typeof raw !== "object") fail("binding row");
    const id = identifier(raw.edition_id,"binding id");
    if (!roster.has(id)) fail("binding: unknown edition " + id);
    const evidence = digest(raw.evidence_sha256,"binding evidence");
    unique(bindings, id, raw.state, "binding");
    const edition = roster.get(id);
    if (raw.state === "review_candidate") {
      object(raw, ["edition_id","state","evidence_sha256","template_id","template_version","binding_sha256","exceptions"], "candidate binding");
      const key = refKey(identifier(raw.template_id,"binding template"),identifier(raw.template_version,"binding version"));
      if (!templates.has(key)) fail("binding: unknown template/version " + id);
      const exceptions = new Map();
      for (const ex of array(raw.exceptions,"exceptions")) {
        object(ex,["id","change_sha256","evidence_sha256"],"exception");
        const exId = identifier(ex.id,"exception id");
        unique(exceptions,exId,{id:exId,change_sha256:digest(ex.change_sha256,"exception change"),evidence_sha256:digest(ex.evidence_sha256,"exception evidence")},"exception");
      }
      const row = {...edition, evidence_sha256:evidence, binding_sha256:digest(raw.binding_sha256,"edition binding"),
        exceptions:[...exceptions.values()].sort((a,b)=>byId(a.id,b.id))};
      if (!groups.has(key)) groups.set(key,[]);
      groups.get(key).push(row);
    } else if (raw.state === "blocked" || raw.state === "not_held") {
      object(raw,["edition_id","state","evidence_sha256","reason_codes"],"non-candidate binding");
      const reasons = new Set(array(raw.reason_codes,"reason_codes").map(x=>identifier(x,"reason code")));
      if (reasons.size === 0 || reasons.size !== raw.reason_codes.length) fail("binding: empty or duplicate reason " + id);
      unresolved.push({...edition,state:raw.state,evidence_sha256:evidence,reason_codes:[...reasons].sort(byId)});
    } else fail("binding: unknown state " + id);
  }
  for (const id of roster.keys()) if (!bindings.has(id)) fail("binding: missing edition " + id);
  const templatePackets = [], exceptionPackets = [];
  for (const key of [...groups.keys()].sort(byId)) {
    const rows = groups.get(key).sort((a,b)=>a.year-b.year || byId(a.id,b.id));
    const base = packet("template",{scope,roster_sha256:rosterDigest,template:templates.get(key),editions:rows},sha256);
    templatePackets.push(base);
    for (const row of rows)
      for (const ex of row.exceptions)
        exceptionPackets.push(packet("exception",{scope,roster_sha256:rosterDigest,template_packet_sha256:base.digest,
          edition_id:row.id,edition_year:row.year,binding_sha256:row.binding_sha256,exception:ex},sha256));
  }
  unresolved.sort((a,b)=>a.year-b.year || byId(a.id,b.id));
  const coverage = [...years.entries()].sort((a,b)=>a[0]-b[0]).map(([y,ids])=>{
    const states=ids.map(id=>bindings.get(id));
    return {year:y,expected:ids.length,review_candidate:states.filter(x=>x==="review_candidate").length,
      blocked:states.filter(x=>x==="blocked").length,not_held:states.filter(x=>x==="not_held").length};
  });
  return {schema:SCHEMA, status:"REVIEW_METADATA_ONLY",scope,roster_sha256:rosterDigest,coverage,
    template_packets:templatePackets,exception_packets:exceptionPackets,unresolved};
}

// Audit exact bytes in a caller-supplied local content-addressed store. This
// is intentionally separate from packet construction and owner decisions.
function verifyReviewArtifacts(input, readArtifact, hashBytes, sha256) {
  buildReviewPlan(input,sha256); // strict schema, identity and roster validation first
  const referenced=new Map(), byRole=new Map();
  function add(hash,role) {
    if (!referenced.has(hash)) referenced.set(hash,0);
    referenced.set(hash,referenced.get(hash)+1);
    byRole.set(role,(byRole.get(role)??0)+1);
  }
  for (const template of input.templates) {
    add(template.template_sha256,"template");
    for (const key of COMPONENTS) add(template.components[key],"component:"+key);
  }
  for (const binding of input.bindings) {
    add(binding.evidence_sha256,binding.state+":evidence");
    if (binding.state!=="review_candidate") continue;
    add(binding.binding_sha256,"edition-binding");
    for (const exception of binding.exceptions) {
      add(exception.change_sha256,"exception-change");
      add(exception.evidence_sha256,"exception-evidence");
    }
  }
  for (const hash of [...referenced.keys()].sort(byId)) {
    let bytes;
    try { bytes=readArtifact(hash); }
    catch { fail("artifact unavailable: "+hash); }
    if (!(bytes instanceof Uint8Array)) fail("artifact bytes required: "+hash);
    if (hashBytes(bytes)!==hash) fail("artifact SHA-256 mismatch: "+hash);
  }
  return {status:"ARTIFACT_BYTES_VERIFIED_ONLY",artifact_count:referenced.size,
    reference_count:[...referenced.values()].reduce((a,b)=>a+b,0),
    references_by_role:Object.fromEntries([...byRole].sort(([a],[b])=>byId(a,b))),
    approval_authority:false,runtime_verified:false,rights_verified:false};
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
  function visit(depth) {
    if(depth>32) fail("JSON: excessive depth");
    ws();
    if(text[i]==="{") {
      i++;ws();const keys=new Set();
      if(text[i]==="}"){i++;return;}
      while(true) {
        ws();const key=string();
        if(keys.has(key)) fail("JSON: duplicate key "+key);
        keys.add(key);ws();i++;visit(depth+1);ws();
        if(text[i++]==="}")return;
      }
    } else if(text[i]==="[") {
      i++;ws();if(text[i]==="]"){i++;return;}
      while(true){visit(depth+1);ws();if(text[i++]==="]")return;}
    } else if(text[i]==='"') string();
    else {while(i<text.length&&!/[\s,}\]]/.test(text[i]))i++;}
  }
  visit(0);
  return decoded;
}

// Read-only adapter for the existing reference inventories. This deliberately
// produces no historical edition payloads or candidate approvals, only aggregate counts.
function auditAtpRoster(atpText, slamText, sha256, detail=false) {
  const atp=parseReviewJson(atpText), slam=parseReviewJson(slamText);
  const scope={id:"diagnostic:atp-2000-2026-pinned-roster",first_year:2000,last_year:2026};
  const hashes=[digest(sha256(atpText),"ATP source text"),digest(sha256(slamText),"GS source text")];
  const input={scope,expected_editions:[],templates:[],bindings:[]};
  const datedByYear=new Map(), coverageByYear=new Map(), slamByYear=new Map();
  const series=new Set(array(slam.series,"GS series").map(s=>identifier(s.series_id,"GS series id")));
  if(series.size!==4 || slam.series.length!==4) fail("GS: four distinct series required");
  if(slam.schema_version!=="grand_slam_source_evidence.v1")fail("GS: unexpected schema");
  const count={atpDated:0,atpNotHeld:0,gsPlayedOrUnknown:0,gsCancelled:0}, states={played:0,cancelled:0,unreviewed:0};
  const inRange=y=>y>=scope.first_year&&y<=scope.last_year;
  function push(id,y,notHeld,h) {
    input.expected_editions.push({id,year:y});
    input.bindings.push({edition_id:id,state:notHeld?"not_held":"blocked",evidence_sha256:h,
      reason_codes:[notHeld?"pinned-source-not-held":"no-reviewed-resolved-binding"]});
  }
  for(const e of array(atp.entities,"ATP entities")) {
    if(!e || !e.payload)fail("ATP: missing payload");
    const p=e.payload,y=year(p.atp_season_year,"ATP source year");
    if(!inRange(y))continue;
    if(e.entity_kind==="tennis.calendar.occurrence.reference.v1") {
      const id=identifier(e.source_entity_id,"ATP occurrence id"), s=identifier(p.series_id,"ATP series id");
      if(id!=="atp_"+y+"_"+s)fail("ATP: occurrence identity mismatch");
      if(!datedByYear.has(y))datedByYear.set(y,new Set());
      const set=datedByYear.get(y);
      if(set.has(s))fail("ATP: duplicate dated series");
      set.add(s);push(id,y,false,hashes[0]);count.atpDated++;
    } else if(e.entity_kind==="tennis.calendar.coverage.reference.v1") {
      unique(coverageByYear,y,p,"ATP coverage");
    } else fail("ATP: unexpected entity kind");
  }
  for(let y=scope.first_year;y<=scope.last_year;y++) {
    const p=coverageByYear.get(y), dated=datedByYear.get(y);
    if(!p||!dated)fail("ATP: missing coverage or dated rows");
    const cancelled=array(p.known_not_held_series_ids,"ATP known-not-held");
    const undated=array(p.undated_series_ids,"ATP undated");
    if(undated.length)fail("ATP: unresolved undated coverage, update adapter before acceptance");
    if(dated.size!==p.dated_series_count || dated.size+cancelled.length!==p.roster_series_count)
      fail("ATP: coverage count mismatch");
    for(const s of cancelled) {
      identifier(s,"ATP not-held series id");
      if(dated.has(s))fail("ATP: dated and not-held overlap");
      push("atp_"+y+"_"+s,y,true,hashes[0]);count.atpNotHeld++;
    }
  }
  for(const e of array(slam.inventory,"GS inventory")) {
    const y=year(e.year,"GS year");
    if(!inRange(y))continue;
    if(!series.has(e.series_id)||e.occurrence_id!=="atp_"+y+"_"+e.series_id)fail("GS: occurrence identity mismatch");
    if(!Object.prototype.hasOwnProperty.call(states,e.status))fail("GS: unknown status");
    if(!slamByYear.has(y))slamByYear.set(y,new Set());
    const set=slamByYear.get(y);if(set.has(e.series_id))fail("GS: duplicate series");
    set.add(e.series_id);states[e.status]++;
    const cancelled=e.status==="cancelled";push(e.occurrence_id,y,cancelled,hashes[1]);
    if(cancelled)count.gsCancelled++;else count.gsPlayedOrUnknown++;
  }
  for(let y=scope.first_year;y<=scope.last_year;y++)
    if(slamByYear.get(y)?.size!==4)fail("GS: incomplete year");
  const plan=buildReviewPlan(input,sha256);
  const totals=plan.coverage.reduce((acc,row)=>{
    for(const key of ["expected","review_candidate","blocked","not_held"])acc[key]+=row[key];
    return acc;
  },{expected:0,review_candidate:0,blocked:0,not_held:0});
  return {...(detail ? {unresolved:plan.unresolved} : {}),status:"PINNED_ROSTER_DIAGNOSTIC_ONLY",source_text_sha256:hashes,scope,counts:count,gs_statuses:states,
    roster_sha256:plan.roster_sha256,totals,coverage:plan.coverage,template_packet_count:plan.template_packets.length,
    exception_packet_count:plan.exception_packets.length};
}
// Offline, source-pinned diagnostic. Never writes a package or grants approval.
const PINS = {
  "roster": "6b00f37c9669516341504d1897de40dc33cc89bd89e182d89bf277abd2f024b1",
  "inputs": [
    "c4783a2196a9c63a7ccf071cfe09c7d8c04b85baef3f34a168a86cdff2fc2fe5",
    "712c161ef34c335c4a2b58fafed2491b2e24ba7042610305f689c6efa25a2707"
  ],
  "seeds": [
    {
      "id": "q16-main28-seed-layers",
      "sha256": "ae47fcf9e8116b288417b26e60691a3bef79945669265fe650be0782c60c4c81"
    },
    {
      "id": "q16-main32-seed-layers",
      "sha256": "98ace3b7d186eff1477d01d09ccf7a365cfbb9a7e93b530672ac7130ecbd5ea5"
    },
    {
      "id": "q24-main32-seed-layers",
      "sha256": "0922aa7d9bdb7c384a3d203a831a9444b73d70db4845ccf2ec5fab450678ae0d"
    },
    {
      "id": "q16-main48-seed-layers",
      "sha256": "9e372a34b35297761d7883c7f6e07b20d47cf14980242dbda49c5d54b4801018"
    },
    {
      "id": "q24-main48-seed-layers",
      "sha256": "ec45884e5e81b0ac75cd8969b326d906f66c7b653441d2d4d7857cd21456b057"
    },
    {
      "id": "q28-main56-seed-layers",
      "sha256": "327990e1e952748fce0f822d523cda21094fdfb010171c20f79bd099e2f43556"
    },
    {
      "id": "q48-main96-seed-layers",
      "sha256": "34829193e2eabd6c960c680fd105fbac9870ac702c966479d7c5a1b738186976"
    }
  ]
};
const HISTORY = [
  {
    "year": 2000,
    "rule_records": 6,
    "evidence": "contemporary Race and Finals; Entry candidate",
    "open": "reform from earlier scale, exact transition and ranking initialization; no manufactured 1999 season"
  },
  {
    "year": 2001,
    "rule_records": 7,
    "evidence": "contemporary Race cases; common secondary Entry reconstruction",
    "open": "Grand Slam seeding changes within season, not January blanket; Q discrepancy"
  },
  {
    "year": 2002,
    "rule_records": 7,
    "evidence": "contemporary Race newsletter/results; Entry secondary",
    "open": "Wimbledon-specific surface seeding, exact Q/Entry rules"
  },
  {
    "year": 2003,
    "rule_records": 7,
    "evidence": "candidate reconstruction plus Finals evidence",
    "open": "no complete rulebook or proven invariant from 2002"
  },
  {
    "year": 2004,
    "rule_records": 8,
    "evidence": "candidate tables and event-specific evidence",
    "open": "ad hoc shortened final vs rule change; Olympics out of package"
  },
  {
    "year": 2005,
    "rule_records": 8,
    "evidence": "Finals and secondary period reconstruction",
    "open": "distinct compensation/bonus points; exact WC/LL/qualification requirements unknown"
  },
  {
    "year": 2006,
    "rule_records": 12,
    "evidence": "normative text mirror; some table columns reconstructed",
    "open": "authentic visual matrix/column ambiguity; later evidence cannot authorize 2000–05"
  },
  {
    "year": 2007,
    "rule_records": 12,
    "evidence": "comparative normative text; RR/KO table extraction not fully visual",
    "open": "dated partial round-robin trial, separate geometry and conditional awards; return to KO"
  },
  {
    "year": 2008,
    "rule_records": 12,
    "evidence": "original PDF point tables visually checked",
    "open": "no blanket rule inheritance; next season transition and match-format scope"
  },
  {
    "year": 2009,
    "rule_records": 11,
    "evidence": "secondary candidates with contemporary draw forms",
    "open": "new category system; older score conversion and exact normative Q timing still unresolved"
  },
  {
    "year": 2010,
    "rule_records": 11,
    "evidence": "candidate + conflicting contemporary forms",
    "open": "differing Q awards by event/form and disputed effective changes"
  },
  {
    "year": 2011,
    "rule_records": 12,
    "evidence": "candidate + contemporary forms",
    "open": "partial-year ranking change hypothesis and Q conflicts"
  },
  {
    "year": 2012,
    "rule_records": 11,
    "evidence": "normative end-of-year fragments, other cells candidate or form-specific",
    "open": "end-year text is not proof of entire year; transition dates"
  },
  {
    "year": 2013,
    "rule_records": 0,
    "evidence": "missing season shard; edition evidence separately",
    "open": "do not extend 2012 or backdate 2015"
  },
  {
    "year": 2014,
    "rule_records": 0,
    "evidence": "same",
    "open": "transition comparison against 2015 needs evidence"
  },
  {
    "year": 2015,
    "rule_records": 15,
    "evidence": "normative point table, draw-size normalization partly secondary",
    "open": "April/May entry and LL amendments; September revision not blanket date"
  },
  {
    "year": 2016,
    "rule_records": 16,
    "evidence": "normative table incl. visual confirmation",
    "open": "changed Q geometry, timed alternate sign-in; larger-main Q award conflict"
  },
  {
    "year": 2017,
    "rule_records": 17,
    "evidence": "normative point table + contradictory event forms",
    "open": "Next Gen unranked, partial-year PR/alternate changes, Q conflict"
  },
  {
    "year": 2018,
    "rule_records": 18,
    "evidence": "rulebook/text mirror/media guide",
    "open": "continued Q conflict; PR, SE/medical conditions and date scope"
  },
  {
    "year": 2019,
    "rule_records": 21,
    "evidence": "early media guide + later rulebook",
    "open": "separate dates for Finals tiebreak and ordinary Q entry; lower-tour and team changes context only"
  },
  {
    "year": 2020,
    "rule_records": 9,
    "evidence": "original and July rulebook point tables",
    "open": "exceptional ranking freeze, replacement, restart and amendments; cancellation vs Draft; entry/format evidence partial"
  },
  {
    "year": 2021,
    "rule_records": 0,
    "evidence": "no season shard",
    "open": "COVID successor regime requires existing evidence review rather than projected 2020"
  },
  {
    "year": 2022,
    "rule_records": 0,
    "evidence": "no season shard",
    "open": "return-to-normal ranking and edition-specific exceptions"
  },
  {
    "year": 2023,
    "rule_records": 0,
    "evidence": "no season shard",
    "open": "year-wide applicability not established"
  },
  {
    "year": 2024,
    "rule_records": 0,
    "evidence": "modern edition data and method/rules notes",
    "open": "distinct source versions, separate cutoffs and per-event LE/SE evidence; see §2"
  },
  {
    "year": 2025,
    "rule_records": 0,
    "evidence": "modern edition data and method/rules notes",
    "open": "dated category/geometry revisions; conditional award notes still open"
  },
  {
    "year": 2026,
    "rule_records": 1,
    "evidence": "special entry research only",
    "open": "March rulebook revision vs exact effective date; cross-week accelerator allocation and specific event override"
  }
];

// Discovery dates and review routing only. No inferred effective intervals.
const BOUNDARIES = [
  [2000,"ranking","transition",null,"Race vs Entry and historical initialization"],
  [2001,"seeding","edition",null,"Early Slams vs Wimbledon onward"],
  [2007,"format","trial",null,"RR24, RR48 and staged knockout into groups. Check each graph"],
  [2009,"category","season",null,"Map the 2008 category transition separately from point conversion"],
  [2009,"points","conversion",null,"Existing results need independent conversion evidence"],
  ...[2010,2011,2012].map(year=>[year,"qualification","conflict",null,"Resolve conflicting point forms by draw structure"]),
  [2015,"entry","source-date","2015-04-26","Check applicability of entry and LL amendments"],
  [2015,"entry","tournament-week","2015-05-04","Separate the affected tournament week from publication"],
  [2016,"entry","sign-in","2016-07-04","Alternate sign-in needs the local clock"],
  [2017,"entry","trial","2017-07-03","Protected ranking and alternate rules require separate evidence"],
  [2017,"qualification","revision-window",null,"July 26/27 chronology unresolved"],
  [2017,"format","edition",null,"Review Next Gen eligibility separately from unranked status"],
  [2019,"finals","rule-change","2019-03-08","Review Finals tie-break scope"],
  [2019,"qualification","clarification","2019-07-01","Check which qualifying lists this affects"],
  [2020,"ranking","suspension","2020-03-12","Interruption of play"],
  [2020,"ranking","frozen-table","2020-03-16","Publication held as a separate historical reference"],
  [2020,"ranking","announcement","2020-07-06","Policy notice only"],
  [2020,"ranking","resumption","2020-08-24","Check replacement rules and September addendum separately"],
  [2021,"ranking","evidence-gap",null,"Do not project the 2020 terms forward"],
  [2022,"ranking","evidence-gap",null,"Exact restoration of ordinary counting remains open"],
  [2024,"entry","source-revision","2024-01-22","Earlier lists cannot establish zero LE or SE reservations"],
  [2025,"category","edition",null,"Compare category, draw size and earlier-season deadlines by occurrence"],
  [2026,"entry","partial-revision",null,"March source revision and shared-week reservations need exact scope"],
];

function historyReview() {
  const reference="https://github.com/Jasmetk0/squash-tour-beta/blob/53814bb3d563da2810004f0cb7cf44eaca27f28e/docs/coordination/packages/UNIVERSAL_HISTORICAL_RULE_TIMELINE.md";
  return HISTORY.map(row=>({...row,reference,
    boundaries:BOUNDARIES.filter(([year])=>year===row.year).map(([,component,kind,date,scope])=>({
      component,kind,observed_date:date,scope,effective_from:null,status:"open",
    })),
    special_counting:{mandatory:null,mandatory_zero:null,bonus:null,freeze:null},
  }));
}

function requirePin(ok) {
  if (!ok) throw new Error("Coverage evidence changed. Review the inventory and create a new revision.");
}

function seedIndex(rows, packets, fingerprint) {
  const groups = new Map(), index = new Map();
  for (const packet of packets) {
    requirePin(packet.approval===false && packet.distribution===false && packet.status==="draft-evidence-only");
    for (const component of packet.components) {
      requirePin(!groups.has(component.id));
      groups.set(component.id, {component, members:[]});
    }
    for (const source of packet.sources) {
      const profiles = rows.filter(r=>r.year===source.year && r.profile==="reported_present");
      requirePin(profiles.length===source.profiles);
      const indices = source.indices ?? {
        "q16-main28-seed-layers":source.main28, "q16-main32-seed-layers":source.main32,
      };
      for (const [id, positions] of Object.entries(indices)) {
        const group = groups.get(id);
        requirePin(group && Array.isArray(positions));
        for (const pos of positions) {
          const row = profiles[pos-1];
          requirePin(Number.isSafeInteger(pos) && row && !index.has(row.id));
          group.members.push([row.year+"/"+row.id.slice(9), source.commit]);
          index.set(row.id, group.component);
        }
      }
    }
  }
  requirePin(groups.size===PINS.seeds.length && index.size===202);
  for (const pin of PINS.seeds) {
    const group = groups.get(pin.id);
    group.members.sort(([a],[b])=>a<b?-1:a>b?1:0);
    requirePin(fingerprint(group)===pin.sha256);
  }
  return index;
}

function route(row, category, seed) {
  const exceptions = ["check-ordinary-policy"];
  if (row.year===2026) exceptions.push("reconcile-provisional-source");
  if (row.year===2020 || row.year===2021) exceptions.push("review-emergency-ranking");
  if (category==="atp_finals") exceptions.push("review-finals-format-and-race");
  if (category==="next_gen_finals") exceptions.push("review-age-cutoff-and-unranked-status");
  if (category==="grand_slam" && row.year===2026) exceptions.push("reconcile-slam-status");
  return {...row,category,inputs_verified:false,format_template:null,
    qualification:seed ? {component:seed.id,revision:seed.revision,policy:seed.policy,
      main:seed.main_entrants,sections:seed.qualification_sections,seeds:seed.qualification_seed_count,
      status:"component_proposal_only"} : null,
    entry_template:null,award_template:null,ranking_policy:null,calendar:"unvalidated",
    exception_review:exceptions,runtime:"no_edition_proof",approval:"unconfirmed",rights:"uncleared"};
}

// Geometry correspondence only. Never assign a date, field policy or approval from shape.
function summarizePilot(editions, evidence) {
  const keys = new Map(evidence.map(x=>[x.id,x]));
  requirePin(keys.size === evidence.length && editions.length>0);
  const compiled = new Set(), exercised = new Set();
  for (const row of editions) {
    const proposal = row.qualification;
    if (!proposal) continue;
    const source = keys.get(proposal.component);
    if (!source) continue;
    requirePin(proposal.revision===source.revision && proposal.policy===source.policy);
    requirePin(!compiled.has(row.id));
    compiled.add(row.id);
    if (source.exercised) exercised.add(row.id);
  }
  const measure = count=>({count, percent:Math.round(count*10000/editions.length)/100});
  return {denominator:editions.length, compiled_shape:measure(compiled.size),
    played_shape:measure(exercised.size), historical_edition_credit:measure(0)};
}

function pilotBySeason(editions, evidence) {
  const years = [...new Set(editions.map(row=>row.year))].sort((a,b)=>a-b);
  return years.map(year=>({
    year, ...summarizePilot(editions.filter(row=>row.year===year),evidence),
  }));
}

function phaseSeedEvidence(editions) {
  const remaining = {tested_commit:"d8cde8f3d226278978972fb5d23d1a6a3f63e52a", job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51776441656/job/160065582572"};
  const baseline = {tested_commit:"ff928efa220b9722196231d573cec132b1846857", job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51772203563/job/160052002665"};
  const large = {tested_commit:"54e0079d249de47ab0bf9ef09ef363f97cdc6db0", job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51774890364/job/160060651192"};
  const played = new Map([
    ["q16-main28-seed-layers",baseline],["q16-main32-seed-layers",baseline],
    ["q48-main96-seed-layers",large],
    ["q24-main32-seed-layers",remaining], ["q16-main48-seed-layers",remaining],
    ["q24-main48-seed-layers",remaining], ["q28-main56-seed-layers",remaining],
  ]);
  const compiled = new Set([
    "q16-main28-seed-layers",
    "q16-main32-seed-layers",
    "q24-main32-seed-layers",
    "q16-main48-seed-layers",
    "q24-main48-seed-layers",
    "q28-main56-seed-layers",
    "q48-main96-seed-layers",
  ]);
  const evidence = PINS.seeds.filter(pin=>compiled.has(pin.id)).map(({id,sha256})=>({
    id,sha256,revision:1,policy:"template-count.v2",exercised:played.has(id),
    played_evidence:played.get(id)??null,
  }));
  requirePin(evidence.length===compiled.size && [...played.keys()].every(id=>compiled.has(id)));
  const shapes = summarizePilot(editions,evidence);
  const largeOnly = summarizePilot(editions,evidence.filter(row=>row.played_evidence===large));
  return {
    source:"native_entry_portfolio_edition.v13", scope:"synthetic-direct-only", ...baseline,
    components:evidence, ...shapes, final_walkover_preview_shape:largeOnly.played_shape,
    by_season:pilotBySeason(editions,evidence),
  };
}

// Count the union of matching *seed geometries* once per question. Multiple careers
// can exercise one component. Their nominations and publication roles stay synthetic.
const LL_ROLES = ["main_entry","qualification_entry","main_seed","qualification_seed"];
function nominationEvidence(editions, trials, seeds=PINS.seeds) {
  const sources = new Map(seeds.map(pin=>[pin.id,pin.sha256]));
  const cases = new Set(), geometry = new Map();
  for (const trial of trials) {
    const {id,main,q,seeds:count,main_wc,q_wc,job,tested_commit,role,best_n} = trial;
    requirePin(sources.has(id) && id==="q"+q+"-main"+main+"-seed-layers" && q===2*count);
    requirePin(Number.isSafeInteger(main_wc) && main_wc>0 && main_wc<main-q/4);
    requirePin(Number.isSafeInteger(q_wc) && q_wc>0 && q_wc<q);
    requirePin(/^[0-9a-f]{40}$/.test(tested_commit) && /^https:\/\/github\.com\/Jasmetk0\/squash-tour-beta\/actions\/runs\/\d+\/job\/\d+$/.test(job));
    requirePin(role===null || LL_ROLES.includes(role));
    requirePin(best_n===null || JSON.stringify(best_n)==="[15,4,1,2]");
    const key = job+"#"+id;
    requirePin(!cases.has(key));
    cases.add(key);
    const members = editions.filter(row=>row.qualification?.component===id);
    requirePin(members.length>0 && members.every(({qualification:c})=>
      c.main===main && c.seeds===count && c.sections.length*4===q && c.sections.every(width=>width===4)));
    geometry.set(id,{id,sha256:sources.get(id),revision:1,policy:"template-count.v2",exercised:true});
  }
  function scope(filter) {
    const evidence = [...new Set(trials.filter(filter).map(t=>t.id))].map(id=>geometry.get(id));
    return {...summarizePilot(editions,evidence), by_season:pilotBySeason(editions,evidence)};
  }
  // Filter trials before grouping by component. Two unrelated single-feature
  // careers can never establish that their rules worked together.
  const combined = t => t.best_n!==null && t.role!==null;
  const byRole = LL_ROLES.map(role=>[role,scope(t=>combined(t) && t.role===role)]);
  return {source:"native_entry_portfolio_edition.v14",scope:"synthetic-nominations-seed-geometry-only",
    trials,components:[...geometry.values()],any_nominations:scope(()=>true),
    dated_best_n:scope(t=>t.best_n!==null),lucky_loser_order:scope(t=>t.role!==null),
    dated_lucky_loser_order:scope(combined),dated_lucky_loser_by_role:Object.fromEntries(byRole)};
}

function nominationTrials() {
  function run(sha,job) {
    return (main,q,main_wc,q_wc,dated=false,role=null)=>({
      id:"q"+q+"-main"+main+"-seed-layers",main,q,seeds:q/2,main_wc,q_wc,
      best_n:dated?[15,4,1,2]:null,role,tested_commit:sha,
      job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/"+job,
    });
  }
  const small=run("455379cc2e2078631086c57865304f703484a336","51780230990/job/160077741064");
  const padded=run("aae0e66e3c44880ac698affdab30eb3acfe942de","51780831112/job/160079655571");
  const dated=run("2e5ec78f7f0a32f0384965e325730a78aefa947d","51780923326/job/160079950241");
  const entryQ=run("d1de551af78e9c85fdf5a65c114324949d5dc05c","51781553611/job/160081979589");
  const wide=run("d1de551af78e9c85fdf5a65c114324949d5dc05c","51781856616/job/160082902191");
  const middle=run("d1de551af78e9c85fdf5a65c114324949d5dc05c","51781862161/job/160082920305");
  const finalGroup=run("16c6cecf57cc38c0b98a61e8d238f1e154b83eb2","51787085842/job/160099614384");
  return [small(28,16,3,2),small(32,16,3,3),padded(48,24,4,2),dated(28,16,3,2,true),
    entryQ(32,24,3,3,true,"qualification_entry"),
    wide(96,48,8,4,true,"main_seed"),
    middle(56,28,4,4,true,"qualification_seed"),
    middle(48,16,4,2,true,"main_entry"),
    finalGroup(28,16,3,2,true,"qualification_entry"),
    finalGroup(32,16,3,3,true,"main_seed"),
    finalGroup(48,24,4,2,true,"qualification_seed")];
}

// Optional offline #2258 projection. Keep review metadata separate from authored inputs.
const MODERN_SOURCE = {
  source_commit:"53814bb3d563da2810004f0cb7cf44eaca27f28e",
  sha256:"799bbb4ac7d4af46adf2f10f56041d52535adfa81b9f39ab35316854f10e7688",
  scope:"research-metadata-only",
};

function parseCrosswalkRow(line) {
  const cells = line.split("|").slice(1,-1).map(cell=>cell.trim());
  requirePin(cells.length===8);
  const [link,category,, ,q,quality,shape,labels] = cells;
  const match = link.match(/^\[`(atp_(2024|2025)_[a-z0-9_]+)`\]\(/);
  requirePin(match);
  const [summary,vector] = quality.split(" · ");
  const gates = vector?.split(" ");
  const values = {"✓":"covered","*":"qualified","?":"missing"};
  requirePin(gates?.length===9 && gates.every(token=>Object.hasOwn(values,token)));
  const fields = Object.fromEntries([..."ITHEDRBPZ"].map((key,i)=>[key,values[gates[i]]]));
  const missing = Object.keys(fields).filter(key=>fields[key]==="missing");
  requirePin(summary===(missing.length ? "OPEN "+missing.join(",") : "N*"));
  const flags = labels==="—" ? [] : labels.split(", ");
  const prior = flags.includes("prior-year Q");
  return {id:match[1],year:Number(match[2]),category,evidence:{
    gates:fields,missing,profile_equivalence:shape==="—"?null:shape,flags,
    qualification_evidence:q==="no onsite Q"?"no_onsite":prior?"prior_calendar_year":"reported",
    run_boundary:null,
  }};
}

function attachCrosswalk(report, text, sha256) {
  requirePin(sha256(text)===MODERN_SOURCE.sha256);
  const rows = text.split("\n").filter(line=>line.startsWith("| [`atp_")).map(parseCrosswalkRow);
  const exact = new Map(rows.map(row=>[row.id,row]));
  const current = report.editions.filter(row=>row.year===2024 || row.year===2025);
  requirePin(rows.length===127 && exact.size===127 && current.length===127 &&
    new Set(current.map(row=>row.id)).size===127);
  for (const row of current) {
    const source = exact.get(row.id);
    requirePin(source && source.year===row.year && source.category===row.category &&
      row.profile==="reported_present" && !Object.hasOwn(row,"crosswalk"));
  }
  for (const row of current) row.crosswalk = exact.get(row.id).evidence;
  const count = test=>rows.filter(({evidence})=>test(evidence)).length;
  report.modern_review = {...MODERN_SOURCE, matched:rows.length,
    explicitly_missing:count(e=>e.missing.length>0), conflict:count(e=>e.flags.includes("conflict")),
    prior_year_q:count(e=>e.qualification_evidence==="prior_calendar_year"),
    no_onsite_q:count(e=>e.qualification_evidence==="no_onsite"),
    with_seed_proposal:current.filter(row=>row.qualification).length};
}

const ADMISSION_SOURCE = {
  commit:"53814bb3d563da2810004f0cb7cf44eaca27f28e",
  path:"docs/coordination/packages/atp_admission_evidence_routing.json",
  sha256:"86a5f9c0c47760c441c1ea8f50af74ebf5baca00c54458a39c98fe020b12b4db",
};

function topicRoutes(topics, groups) {
  const statuses = new Map();
  for (const {status,topics:members} of groups) {
    for (const topic of members) {
      requirePin(topics.includes(topic) && !statuses.has(topic));
      statuses.set(topic,status);
    }
  }
  requirePin(statuses.size===topics.length);
  return Object.fromEntries(topics.map(topic=>[topic,statuses.get(topic)]));
}

function entryResearchScope(row) {
  if (row.category==="grand_slam") return "separate_grand_slam";
  if (["atp_finals","next_gen_finals"].includes(row.category)) return "separate_finals";
  return "season_research_only";
}

function admissionIndex(input) {
  const {sources,topics,years,boundaries} = input;
  requirePin(input.schema==="research_admission_routing_review.v1" && input.state==="draft" &&
    input.rights==="blocked_ip02" && years.length===27 && sources.length===41 && boundaries.length===18);
  const known = new Set(sources.map(x=>x.id));
  const index = new Map();
  for (const year of years) {
    requirePin(year.year===2000+index.size && year.state==="draft" && year.publication==="blocked_ip02" &&
      year.sources.every(key=>known.has(key)));
    index.set(year.year,{coverage:year.sourceCoverage,sources:year.sources,
      topics:topicRoutes(topics,year.routing),boundaries:[]});
  }
  for (const item of boundaries) {
    requirePin(item.state==="draft" && item.evidence.every(key=>known.has(key)) &&
      item.years.every(y=>index.has(y)) && item.topics.every(t=>topics.includes(t)));
    for (const year of item.years) index.get(year).boundaries.push(item.id);
  }
  return index;
}

// These are review queues. No topic status or boundary can grant an edition a seat.
const RESERVATION_TOPICS = ["se","le"];

function reservationQueue(row,index,boundaries) {
  const scope = entryResearchScope(row);
  const review = {scope,edition_rule:null,quota:null,allocation:null,release:null,topics:{}};
  if (scope!=="season_research_only") return review;
  const season = index.get(row.year);
  for (const kind of RESERVATION_TOPICS) {
    const status = season?.topics[kind];
    requirePin(typeof status==="string" && status.length>0);
    const relevant = boundaries.filter(b=>b.years.includes(row.year) && b.topics.includes(kind));
    review.topics[kind] = {season_status:status,open_boundaries:relevant.map(b=>b.id)};
  }
  return review;
}

function reservationSummary(editions) {
  const ids = new Set(editions.map(row=>row.id));
  requirePin(editions.length>0 && ids.size===editions.length);
  const measure = count=>({count,percent:Math.round(count*10000/editions.length)/100});
  const ordinary = editions.filter(row=>row.reservation_review.scope==="season_research_only");
  const groups = {};
  const flagged = new Set();
  for (const kind of RESERVATION_TOPICS) {
    const byStatus = new Map(), byBoundary = new Map();
    for (const row of ordinary) {
      const {season_status,open_boundaries} = row.reservation_review.topics[kind];
      byStatus.set(season_status,(byStatus.get(season_status)??0)+1);
      for (const id of new Set(open_boundaries)) {
        flagged.add(row.id);
        byBoundary.set(id,(byBoundary.get(id)??0)+1);
      }
    }
    const ordered = counts=>Array.from(counts,([id,n])=>({id,...measure(n)}))
      .sort((a,b)=>b.count-a.count || (a.id<b.id ? -1 : a.id>b.id ? 1 : 0));
    groups[kind] = {season_status:ordered(byStatus),boundary_review:ordered(byBoundary)};
  }
  return {denominator:editions.length,ordinary:measure(ordinary.length),
    separate:measure(editions.length-ordinary.length),any_boundary_review:measure(flagged.size),
    by_topic:groups,historical_edition_credit:measure(0),synthetic_checks:[
      {pr:2445,commit:"f0f01df859234567754992d7068081ee09fcca49",job:"160126280180",
       main:28,q:16,q_seeds:4,assigned:2,released:1,scope:"field_repair_draw_schedule"},
      {pr:2446,commit:"da39e6fe56048aa73e5da68b5f21b60a18f07155",job:"160127407141",
       main:6,q:8,q_seeds:2,assigned:0,released:1,scope:"synthetic_career_both_lineages"},
      {pr:2449,commit:"688e87d05eb07cc67b7b9d10c3b89e18a978eb67",job:"160152332721",
       main:6,q:8,q_seeds:2,assigned:1,released:0,scope:"conditional_nomination_both_lineages"},
      {pr:2449,commit:"c2d05c57b1f8716cdcdcc9a555aa0dec2d26ec78",job:"160154903610",
       main:6,q:8,q_seeds:2,assigned:1,released:0,scope:"conditional_nomination_admin_best_n_both_lineages"},
    ]};
}

// A year-topic match is a research question, not an edition rule. Only
// a literal candidate ID in the cited source set identifies an exact witness.
function admissionQuestions(row,season,boundaries) {
  const scope=entryResearchScope(row);
  const review={scope,season_ref:null,source_listed:false,questions:[]};
  if (scope!=="season_research_only") return review;
  review.season_ref=row.year;
  review.source_listed=season.sources.includes(row.id);
  for (const b of boundaries) {
    if (!b.years.includes(row.year) || b.classification==="observed_gs_case_not_general_atp_rule") continue;
    const cited=b.evidence.includes(row.id);
    requirePin(!cited || review.source_listed);
    review.questions.push({boundary:b.id,source_key_match:cited});
  }
  return review;
}

function admissionQueue(editions,input) {
  const total=editions.length;
  const keys=new Set(editions.map(row=>row.id));
  const boundaries=new Map(input.boundaries.map(b=>[b.id,b]));
  requirePin(total>0 && keys.size===total && boundaries.size===input.boundaries.length);
  const measure=n=>({count:n,percent:Math.round(n*10000/total)/100});
  function summarize(rows,include=()=>true) {
    const linked=rows.filter(r=>r.admission_research.questions.some(include));
    const exact=linked.filter(r=>r.admission_research.questions.some(q=>q.source_key_match && include(q)));
    return {year_topic:measure(linked.length),source_key:measure(exact.length),
      seed_proposal:measure(linked.filter(r=>r.qualification?.status==="component_proposal_only").length)};
  }
  const ordinary=editions.filter(row=>row.admission_research.scope==="season_research_only");
  const groups=input.topics.map(topic=>({topic,
    ...summarize(ordinary,q=>boundaries.get(q.boundary).topics.includes(topic))}));
  const by_topic=groups.sort((a,b)=>b.year_topic.count-a.year_topic.count ||
    (a.topic<b.topic ? -1 : a.topic>b.topic ? 1 : 0));
  const sources=input.sources.filter(r=>r.id.startsWith("atp_")).map(r=>r.id);
  const listed=ordinary.filter(r=>r.admission_research.source_listed).length;
  return {denominator:total,union:summarize(ordinary),by_topic,source_keys:sources.length,
    listed:measure(listed),unmatched_source_keys:sources.filter(id=>!keys.has(id)),
    historical_edition_credit:measure(0)};
}

function attachAdmission(report,text,sha256) {
  requirePin(sha256(text)===ADMISSION_SOURCE.sha256 && !report.admission_review);
  const input = parseReviewJson(text);
  const index = admissionIndex(input);
  const scopes = new Map();
  requirePin(report.history.length===27 && report.history.every((r,i)=>r.year===2000+i));
  for (const row of report.editions) {
    requirePin(index.has(row.year));
    const scope = entryResearchScope(row);
    scopes.set(scope,(scopes.get(scope)??0)+1);
    row.reservation_review = reservationQueue(row,index,input.boundaries);
    row.admission_research = admissionQuestions(row,index.get(row.year),input.boundaries);
  }
  for (const row of report.history) row.admission_research=index.get(row.year);
  report.reservation_review = reservationSummary(report.editions);
  report.admission_review = {...ADMISSION_SOURCE,status:"draft",publication:input.rights,
    topic_count:input.topics.length,scopes:Object.fromEntries(scopes),
    research_queue:admissionQueue(report.editions,input),
    boundaries:input.boundaries.map(({id,years,topics,classification,clock,evidence})=>
      ({id,years,topics,classification,clock,evidence,effective_from:null,status:"open"}))};
}

function coverageInputs(args) {
  const paths = [...args], options = new Map();
  while (paths.length>=6 && paths.at(-2).startsWith("--")) {
    const [option,path]=paths.splice(-2);
    requirePin(["--crosswalk","--admission","--profiles-2000","--review-2000","--parent-roster","--w52-reference","--slam-profiles"].includes(option) && !options.has(option) && path && !path.startsWith("--"));
    options.set(option,path);
  }
  requirePin([4,5].includes(paths.length) && paths.every(p=>!p.startsWith("--")));
  if (options.has("--review-2000")) requirePin(options.has("--profiles-2000") && paths.length===4);
  if (options.has("--w52-reference")) requirePin(options.has("--parent-roster") && options.get("--w52-reference")==="2000-2001");
  if (options.has("--slam-profiles")) requirePin(options.has("--w52-reference"));
  return {paths,options};
}

// Optional, private review of the existing 2000 research snapshot. This is
// deliberately restricted to that collection and its exact internal IDs.
const OPENING_PROFILES = {
  commit:"f56c1dad800d3c44c1d0e5926d5cc6423f5db3a3",
  sha256:"07291a0575e04c05f84bcdfc954e532677bf5bf7794ee11f63b3a994f0542ee0",
};

function checkedStructure(text) {
  const marker = text.split("\n",1)[0].match(/^<!-- tennis-profile (.+) -->$/);
  if (!marker || JSON.parse(marker[1]).coverage.split("|")[7]?.trim()!=="✓") return null;
  const section = text.split(/^### /m).filter(s=>/^D\s/.test(s));
  if (section.length!==1) return null;
  return section[0].replaceAll("*","");
}

function nominal32(text) {
  return pair32Signal(checkedStructure(text));
}

function pair32Signal(body) {
  if (!body) return null;
  if (!/^- Main:?\s*32(?!\d)/m.test(body)) return null;
  const q = body.match(/(?:^- |[.] )Q:?\s*(?:nominální (?:kapacita (?:pavouku )?)?)?(32(?!\d).*)/m);
  if (!q) return null;
  // A nominal bracket, round plan or seed count does not establish entrants.
  return /^32(?:\/32\b|(?: (?:pozic|míst))?(?:,| a) 32 (?:skutečných )?(?:hráčů|obsazených))/u.test(q[1])
    ? "reported_full" : "needs_occupancy_review";
}

// Count inclusive published date intervals within a labelled season.
// A shared date is neither a Run slot collision nor proof of a player's availability.
function publishedDay(value) {
  requirePin(typeof value==="string" && /^\d{4}-\d{2}-\d{2}$/.test(value));
  const time=Date.parse(value+"T00:00:00Z");
  requirePin(Number.isFinite(time) && new Date(time).toISOString().slice(0,10)===value);
  return time/86400000;
}

function publishedIntervals(editions, atp, slams) {
  const sources=new Map();
  for (const e of atp.entities) {
    if (e.entity_kind!=="tennis.calendar.occurrence.reference.v1") continue;
    const p=e.payload;
    sources.set(e.source_entity_id,{year:p.atp_season_year,start:p.start_date,end:p.end_date,
      provisional:p.year_source_state==="provisional_published_schedule"});
  }
  for (const e of slams.inventory) {
    if (e.status==="cancelled") continue;
    sources.set(e.occurrence_id,{year:e.year,start:e.main?.start,end:e.main?.end,unknown:e.status==="unreviewed"});
  }
  return editions.map(({id,year})=>{
    const row=sources.get(id);
    requirePin(row?.year===year);
    if (row.unknown) return {id,year,peak:null};
    const first=publishedDay(row.start), last=publishedDay(row.end);
    requirePin(first<=last && last-first<366);
    const outside=[row.start,row.end].some(value=>Number(value.slice(0,4))!==year);
    return {id,year,first,last,outside,provisional:row.provisional===true};
  });
}

function concurrentDates(rows) {
  const days=new Map();
  for (const row of rows) {
    if (row.peak===null) continue;
    for (let d=row.first;d<=row.last;d++) days.set(d,(days.get(d)??0)+1);
  }
  return rows.map(row=>{
    if (row.peak===null) return row;
    let peak=0;
    for (let d=row.first;d<=row.last;d++) peak=Math.max(peak,days.get(d));
    return {...row,peak};
  });
}

function overlapSummary(rows) {
  const peaks={};
  for (const {peak} of rows) {
    if (peak!==null) peaks[peak]=(peaks[peak]??0)+1;
  }
  return {candidates:rows.length,unresolved:rows.filter(r=>r.peak===null).length,
    provisional:rows.filter(r=>r.provisional).length,outside_label_year:rows.filter(r=>r.outside).length,
    editions_by_peak:peaks};
}

function calendarPressure(editions, atp, slams) {
  const intervals=publishedIntervals(editions,atp,slams);
  const years=[...new Set(intervals.map(r=>r.year))].sort((a,b)=>a-b);
  const observed=years.map(year=>concurrentDates(intervals.filter(r=>r.year===year)));
  const all=observed.flat();
  return {schema:"published-date-pressure.v1",scope:"within-season-inclusive-atp-dates-and-slam-main",
    status:"REVIEW_ONLY",historical_edition_credit:0,totals:overlapSummary(all),
    seasons:observed.map(rows=>({year:rows[0].year,...overlapSummary(rows)})),
    peak_by_edition:Object.fromEntries(all.map(r=>[r.id,r.peak]))};
}

function openingFiles(rows, load, digest, pin) {
  const names = rows.map(r=>{
    const key=/^atp_2000_([a-z0-9_]+)$/.exec(r.id);
    requirePin(key && r.year===2000 && r.profile==="reported_present");
    return key[1]+".md";
  }).sort();
  requirePin(new Set(names).size===names.length);
  const files=names.map(name=>[name,load(name).replaceAll("\r\n","\n")]);
  requirePin(digest(JSON.stringify(files.map(([name,data])=>[name,digest(data)])))===pin);
  return files;
}

// Narrow wording screen for the pinned 2000 structure fields. A seed position
// can be occupied by an unseeded replacement. Never infer status from a slot.
function openingSeedSignal(text) {
  if (nominal32(text)!=="reported_full") return null;
  const section=text.split(/^### /m).find(s=>/^D\s/.test(s)).replaceAll("*","");
  const main=section.match(/^- Main:?\s*([^\n.;]+)/m)?.[1]??"";
  const q=section.match(/(?:^- |[.] )Q:?\s*([^\n.;]+)/m)?.[1]??"";
  const pair=[main,q];
  const full=/^32(?:\/32\b|(?: (?:pozic|míst))?(?:,| a) 32 (?:skutečných )?(?:hráčů|obsazených))/u;
  const eight=/(?:^|[\s,(])(?:osm|8) (?:nasazených|seedů)(?=$|[\s,.)])/u;
  const noBye=/(?:^|[\s,(])(?:bez|0) BYE\b/i;
  const sections=/(?:^|[\s,(])(?:4|čtyři) sekce po (?:8|osmi)(?=$|[\s,.)])/u;
  if (pair.some(s=>/(?:seedových|nasazovacích|nasazených pozic)/iu.test(s))) return "position_wording";
  if (pair.some(s=>/[?]|nedolož|nejas|nejist|nepotvr|rekonstr|odhad|pravděpodob/iu.test(s))) return "review";
  if (full.test(main) && sections.test(q) && pair.every(s=>eight.test(s) && noBye.test(s))) {
    return "paired_counts";
  }
  return "review";
}

const OPENING_SEED_COMPARATOR={
  main:32,qualification:32,main_seeds:8,qualification_seeds:8,
  sections:4,width:8,scope:"synthetic-field-comparison-only",
  tested_commit:"bb4a48b67b5b7b721e4ed91523160a93ac3e6b1f",
  runner:"cb0cd77e1857afc608cc6aa9c2950d4bb7aa5626",
  job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51983799402/job/160726119254"
};

function openingSeedScreen(report, files, fullKeys) {
  const groups={paired_counts:[],position_wording:[],review:[]};
  const peak={};
  for (const [file,text] of files) {
    const signal=openingSeedSignal(text);
    if (!signal) continue;
    const id="atp_2000_"+file.slice(0,-3);
    const depth=report.calendar_pressure.peak_by_edition[id];
    requirePin(Number.isSafeInteger(depth) && depth>0);
    groups[signal].push(id);
    if (signal==="paired_counts") peak[depth]=(peak[depth]??0)+1;
  }
  const ids=new Set(Object.values(groups).flat());
  requirePin(ids.size===fullKeys.length && fullKeys.every(id=>ids.has(id)));
  const count=groups.paired_counts.length;
  const share=n=>({denominator:n,count,percent:Math.round(count*10000/n)/100});
  return {schema:"opening-seed-screen.v1",status:"REVIEW_ONLY",groups,
    paired_counts_peak:peak,season:share(report.editions.filter(r=>r.year===2000).length),
    all_seasons:share(report.editions.length),historical_edition_credit:0,
    comparator:{...OPENING_SEED_COMPARATOR}};
}

// Restricted to the digest-checked short-field queue. This is a comparison
// of field sizes only. A hole in a bracket says nothing about when it arose.
function openingShortSignal(text) {
  if (nominal32(text)!=="needs_occupancy_review") return null;
  const section=text.split(/^### /m).find(s=>/^D\s/.test(s)).replaceAll("*","");
  const q=section.split(/^- Q:?\s/m);
  if (q.length!==2) return null;
  const body=q[1].split(/^- (?!Skutečnost)/m,1)[0];
  const signals=[];
  for (const [source,pattern] of [
    ["reported",/(?:^|[.]\s+)Skutečně (\d+) hráčů/gu],
    ["transcription",/(?:^|[.]\s+)Skutečnost dle [^:\n]+:\s*(\d+) hráčů/gu],
    ["reconstruction",/(?:^|[.]\s+)Rekonstrukce (\d+) obsazených míst/gu],
  ]) {
    for (const match of body.matchAll(pattern)) signals.push({source,players:Number(match[1])});
  }
  if (signals.length!==1 || /[?]/.test(body)) return null;
  const {source,players}=signals[0];
  if (players<=16 || players>=32) return null;
  return {source,players};
}

function openingShortScreen(files, keys) {
  const tests=[
    {players:[27,31],mode:"explicit",job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/52009580609/job/160808554492"},
    {players:[25,26],mode:"explicit",job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/52010192073/job/160810517406"},
    {players:[28,29],mode:"joint",job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/52009582846/job/160808561239"},
  ];
  const by_id={};
  for (const [file,text] of files) {
    const id="atp_2000_"+file.slice(0,-3);
    if (!keys.includes(id)) continue;
    const signal=openingShortSignal(text);
    const trial=tests.find(t=>t.players.includes(signal?.players));
    by_id[id]={source:signal?.source??"open",reported_or_reconstructed:signal?.players??null,
      same_size_synthetic_job:trial?.job??null,initial_bye_authority:null,assignment:null};
  }
  requirePin(new Set(keys).size===keys.length && Object.keys(by_id).length===keys.length);
  return {schema:"opening-short-screen.v1",scope:"occupancy-only",status:"REVIEW_ONLY",
    tested_commit:"1d05f29032216240937cfacac26bd86d647f516c",synthetic_policy:"initial-byes.v1",tests,by_id,
    historical_edition_credit:0};
}

// Narrow screen of structure section D in the pinned 2000 corpus. A number
// describes a candidate field size only, never occupancy, a seed or a rule.
function openingPair(text) {
  const body=checkedStructure(text);
  if (!body) return null;
  const mainLines=body.match(/^- Main:?[ \t]*\d/gm)??[];
  const qLines=body.match(/(?:^- |[.] )Q:?[ \t]*(?:nominální (?:kapacita (?:pavouku )?)?)?\d\d/gm)??[];
  if (mainLines.length!==1 || qLines.length!==1) return null;
  if (pair32Signal(body)) return [32,32];
  const main=[...body.matchAll(/^- Main:?[ \t]*(32|48|56|64|96)(?!\d)(.*)$/gm)];
  const q=[...body.matchAll(/^- Q:?[ \t]*(16|24|28|32|48|56)(?!\d)/gm)];
  if (main.length!==1 || q.length!==1) return null;
  // A 64-position grid can represent a smaller Main field.
  const [,n,note]=main[0];
  if (n==="64" && note.startsWith("pozicový pavouk, 56 hráčů")) return [56,Number(q[0][1])];
  if (n==="64" && !/^ (pozic|míst|hráčů)(,| v) (64 hráčů|64 pozicích)/.test(note)) return null;
  return [Number(n),Number(q[0][1])];
}

// These are private research partitions. They do not have the 'template' or
// 'exception' kind used for complete sporting proposals by buildReviewPlan.
function openingResearchRow(row, profile, screen, slam, sha256) {
  const identity={edition_id:row.id,category:row.category};
  if (row.category==="atp_finals") {
    return {...identity,signal:"finals-format-and-race",source_sha256:PINS.inputs[0]};
  }
  if (row.category==="grand_slam") {
    requirePin(slam && slam.profile_commit===OPENING_PROFILES.commit);
    return {...identity,pair:[128,128],signal:"slam-tier-study",source:slam};
  }
  requirePin(typeof profile==="string");
  const pair=openingPair(profile);
  const source_sha256=sha256(profile);
  if (!pair) return {...identity,signal:"reconcile-structure",source_sha256};
  const signal=screen.get(row.id)??"review-occupancy-and-seeds";
  return {...identity,pair,signal,source_sha256};
}

function openingResearchIndex(rows,sha256) {
  const groups=new Map(), singles=[],seen=new Set();
  for (const row of [...rows].sort((a,b)=>byId(a.edition_id,b.edition_id))) {
    const id=identifier(row.edition_id,"opening edition");
    requirePin(!seen.has(id));
    seen.add(id);
    if (!row.pair) {
      singles.push(row);
      continue;
    }
    const [main,q]=row.pair;
    const key="size-m"+main+"-q"+q;
    if (!groups.has(key)) groups.set(key,[]);
    groups.get(key).push(row);
  }
  const provenance={season:2000,roster_sha256:PINS.roster,profile_source:OPENING_PROFILES};
  const batches=[...groups.keys()].sort(byId).map(id=>
    packet("research-size",{...provenance,id,version:"v1",members:groups.get(id)},sha256));
  const separate=singles.map(row=>packet("research-unassigned",{...provenance,row},sha256));
  const checks=[];
  for (const batch of batches) {
    for (const member of batch.payload.members) {
      if (["paired_counts","slam-tier-study"].includes(member.signal)) continue;
      checks.push(packet("research-check",{edition_id:member.edition_id,reason:member.signal,
        research_size_sha256:batch.digest},sha256));
    }
  }
  return {schema:"opening-size-review.v1",status:"REVIEW_ONLY",edition_count:seen.size,
    batches,separate,checks,common_review:["source-and-conflicts","entry-and-reservations",
      "section-and-seed-policy","dated-publications","w52-and-slots","awards-and-expiry",
      "ranking-counting-and-race","historical-runtime","rights","owner-review"],
    historical_edition_credit:0};
}

function openingSizeReview(report,files,groups,seedScreen,sha256) {
  const screen=new Map();
  for (const [signal,ids] of Object.entries({...groups,...seedScreen.groups})) {
    if (["reported_full","other_or_unresolved"].includes(signal)) continue;
    for (const id of ids) unique(screen,id,signal,"size screen");
  }
  const profiles=new Map(files.map(([name,data])=>["atp_2000_"+name.slice(0,-3),data]));
  const tier=report.slam_tier_study.groups.find(g=>g.main_seeds===16);
  const slams=new Map(tier.profiles.map(p=>[p.id,p]));
  const season=report.editions.filter(r=>r.year===2000);
  const rows=season.map(row=>openingResearchRow(row,profiles.get(row.id),screen,slams.get(row.id),sha256));
  const index=openingResearchIndex(rows,sha256);
  requirePin(screen.size===36 && index.edition_count===69 && index.batches.length===9 &&
    index.separate.length===9 && index.checks.length===42);
  // Protect exact memberships, reasons and evidence, not just totals.
  requirePin(fingerprint(index,sha256)==="1551efbe9883d9b511ddb6b5d6868db662425e1d0d8394fa9d270efd1493840d");
  return index;
}

// The original research gate markers are not component approval. Retain their
// distinct meanings and fail closed on an unfamiliar marker or header layout.
const OPENING_GATE_NAMES=["I","T","H","E","D","R","B","P","Z"];
function openingGateMarkers(text) {
  const marker=text.split("\n",1)[0].match(/^<!-- tennis-profile (.+) -->$/);
  requirePin(marker);
  const columns=parseReviewJson(marker[1]).coverage.split("|").map(s=>s.trim());
  requirePin(columns.length===14 && columns[0]==="" && columns[13]==="" &&
    columns[1]==="2000" && columns[12]==="ROZPRACOVÁNO");
  const values={"✓":"plain-check","✓*":"qualified-check","?":"unresolved"};
  return Object.fromEntries(OPENING_GATE_NAMES.map((name,i)=>{
    requirePin(Object.hasOwn(values,columns[i+3]));
    return [name,values[columns[i+3]]];
  }));
}

// A research-only bundle for the 14 positive paired-count descriptions. This
// is NOT a complete OrdinaryKnockoutTemplate: entry allocations, rule
// identities and all production component/binding digests remain unresolved.
function openingPairedComponentStudy(index,seedScreen,files,sha256) {
  const batches=index.batches.filter(p=>p.payload.id==="size-m32-q32");
  requirePin(batches.length===1 && canonical(seedScreen.comparator)===canonical(OPENING_SEED_COMPARATOR));
  const batch=batches[0];
  requirePin(batch.digest===fingerprint(batch.payload,sha256));
  const selected=batch.payload.members.filter(row=>row.signal==="paired_counts")
    .sort((a,b)=>byId(a.edition_id,b.edition_id));
  const ids=selected.map(row=>row.edition_id);
  const reported=seedScreen.groups.paired_counts;
  requirePin(ids.length===14 && new Set(ids).size===14 &&
    reported.length===14 && canonical([...reported].sort(byId))===canonical(ids));
  const sources=new Map();
  for(const [name,text] of files) unique(sources,name,text,"paired-profile file");
  const members=selected.map(row=>{
    const key=/^atp_2000_([a-z0-9_]+)$/.exec(row.edition_id);
    requirePin(key && row.category==="atp_international_series" &&
      canonical(row.pair)===canonical([32,32]));
    const text=sources.get(key[1]+".md");
    requirePin(typeof text==="string" && sha256(text)===row.source_sha256 &&
      openingSeedSignal(text)==="paired_counts");
    return {edition_id:row.edition_id,source_sha256:digest(row.source_sha256,"paired source"),
      source_state:"work-in-progress",gates:openingGateMarkers(text)};
  });
  const scope=packet("research-scope",{version:"opening-2000-m32-q32.v1",season:2000,
    opening_index_sha256:fingerprint(index,sha256),size_batch_sha256:batch.digest,
    profile_source:OPENING_PROFILES,members,synthetic_comparator:{...OPENING_SEED_COMPARATOR}},sha256);
  const component=(name,observations,unresolved)=>packet("research-component",{
    version:"opening-2000-m32-q32."+name+".v1",scope_sha256:scope.digest,
    component:name,status:"RESEARCH_ONLY",observations,unresolved},sha256);
  const artifacts=[
    component("format",{main_nominal:32,main_reported_occupancy:32,
      qualification_nominal:32,qualification_reported_occupancy:32,
      reported_main_byes:0,reported_qualification_byes:0,
      qualification_sections:[8,8,8,8],evidence:"paired-structure-wording"},[
      "initial-field-vs-observed-attendance","advancement-and-section-rules",
      "direct-wc-and-other-reservations","withdrawal-and-replacement-geometry",
      "squash-match-format-and-historical-adaptation"]),
    component("seeding",{reported_main_seed_count:8,reported_qualification_seed_count:8,
      evidence:"paired-count-wording"},[
      "historical-main-seed-rule","historical-q-seed-rule",
      "placement-layers-and-reallocation","ranking-publications-and-cutoffs"])
  ];
  const gates=Object.fromEntries(OPENING_GATE_NAMES.map(g=>[g,
    Object.fromEntries(["plain-check","qualified-check","unresolved"].map(s=>[
      s,members.filter(m=>m.gates[g]===s).length]))]));
  const queue=[
    {component:"format",state:"partial-research",needs:artifacts[0].payload.unresolved},
    {component:"seeding",state:"partial-research",needs:artifacts[1].payload.unresolved},
    {component:"entry",state:"blocked",needs:["nominal-da-wc-q-pr-se-ll-quotas","cutoffs-eligibility-and-release","reserve-and-replacement-policy"]},
    {component:"calendar",state:"blocked",needs:["planned-q-and-main-intervals","round-slots","explicit-w52-and-run-boundary-mapping"]},
    {component:"award",state:"blocked",needs:["main-and-q-stage-points","race-vs-entry-awards","bonuses-and-inapplicable-vs-zero"]},
    {component:"ranking",state:"blocked",needs:["dated-entry-and-race-policy","mandatory-results-and-bonuses","expiry-transition-and-tiebreaks"]},
    {component:"compiler",state:"blocked",needs:["historical-package-intake-contract","resolved-component-artifacts","actual-import-play-save-replay-verification"]}
  ];
  return {schema:"opening-paired-component-research.v1",status:"REVIEW_ONLY",
    private_output:"required",scope,artifacts,gates,queue,
    complete_template_components:0,historical_edition_credit:0,
    external_gates:["source-rights","independent-evidence-review","owner-approval","historical-runtime-acceptance"]};
}

// Start with an entirely blocked roster. Only an explicit local proposal can
// supply template components, candidate evidence, bindings and exceptions.
function openingReviewInput(index,sha256) {
  const members=index.batches.flatMap(p=>p.payload.members);
  const rows=members.concat(index.separate.map(p=>p.payload.row));
  rows.sort((a,b)=>byId(a.edition_id,b.edition_id));
  const scope={id:"diagnostic:atp-2000:"+fingerprint(index,sha256),first_year:2000,last_year:2000};
  return {scope,templates:[],
    expected_editions:rows.map(r=>({id:r.edition_id,year:2000})),
    bindings:rows.map(row=>({edition_id:row.edition_id,state:"blocked",
      evidence_sha256:fingerprint(row,sha256),reason_codes:["research-only",row.signal]}))};
}

function openingProposal(index,input,sha256) {
  const expected=buildReviewPlan(openingReviewInput(index,sha256),sha256);
  const plan=buildReviewPlan(input,sha256);
  requirePin(plan.roster_sha256===expected.roster_sha256 && plan.coverage[0].not_held===0);
  // A candidate may supply a complete replacement binding. An edition still
  // blocked must retain the exact pinned research evidence and triage reasons.
  const blocked=new Map(expected.unresolved.map(row=>[row.id,row]));
  requirePin(plan.unresolved.every(row=>blocked.has(row.id) &&
    canonical(row)===canonical(blocked.get(row.id))));
  return plan;
}

function openingReview(report, load, digest, sourceEvidence, geometryEvidence) {
  const season=report.editions.filter(r=>r.year===2000);
  const ordinary=season.filter(r=>!["grand_slam","atp_finals","next_gen_finals"].includes(r.category));
  requirePin(season.length===69 && ordinary.length===64);
  const files=openingFiles(ordinary,load,digest,OPENING_PROFILES.sha256);
  const groups={reported_full:[],short_review:[],irregular_review:[],occupancy_open:[],other_or_unresolved:[]};
  // Secondary triage only for the pinned non-full records. Never infer a
  // default occupancy, a seed count or a rule from observed bye positions.
  const irregular=new Set(["brighton_2000","s_hertogenbosch"]);
  const short=new Set(["bogota_colombia_2001","belgrade_clay_2021","brussels","doha",
    "gstaad","newport","san_marino_2000"]);
  for (const [name,text] of files) {
    const key=name.slice(0,-3);
    const signal=nominal32(text);
    let group=signal??"other_or_unresolved";
    if (signal==="needs_occupancy_review") {
      group=irregular.has(key) ? "irregular_review" : short.has(key) ? "short_review" : "occupancy_open";
    }
    groups[group].push("atp_2000_"+key);
  }
  requirePin(groups.reported_full.length===23 && groups.irregular_review.length===irregular.size &&
    groups.short_review.length===short.size && groups.occupancy_open.length===4 &&
    groups.other_or_unresolved.length===28);
  const seed_screen=openingSeedScreen(report,files,groups.reported_full);
  const size_review=openingSizeReview(report,files,groups,seed_screen,digest);
  const component_review=openingPairedComponentStudy(size_review,seed_screen,files,digest);
  // Pin v1's complete private component-study output, not merely its counts.
  requirePin(fingerprint(component_review,digest)==="9c2040fe3dd9f387c44026762d2c7376f41c64a8ba44791ef90daf587703f5e5");
  return {schema:"opening-qualification-review.v1",status:"REVIEW_ONLY",source:OPENING_PROFILES,
    season:2000,season_denominator:season.length,ordinary_denominator:ordinary.length,groups,
    seed_screen,
    size_review,component_review,
    ...(sourceEvidence===undefined?{}:{source_evidence_review:sourceEvidence(component_review,files)}),
    ...(geometryEvidence===undefined?{}:{geometry_evidence_review:geometryEvidence(size_review,files)}),
    short_screen:openingShortScreen(files,groups.short_review),
    comparator:{scope:"synthetic-balanced-draw-and-play-only",main:32,sections:4,width:8,
      min_entrants:16,max_entrants:32,tested_commit:"d299a0989ca25108a767b4540dcf1bba16ca1bef",
      job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51839603607/job/160267063399"},
    historical_edition_credit:0};
}

// Offline comparison only. Keep the two 2001 groups distinct even if a year
// has one ranking policy. Do not extrapolate to later profiles or to Entry.
function slamTierStudy(editions) {
  const sources = new Map([
    [2000,"f56c1dad800d3c44c1d0e5926d5cc6423f5db3a3"],
    [2001,"a3451f35f7435c7a8166ef2416a33bd9d57bf327"],
  ]);
  const series = ["australian_open","roland_garros","wimbledon","us_open"];
  const rows = new Map(editions.map(r=>[r.id,r]));
  requirePin(rows.size===editions.length);
  const reduced=[], standard=[];
  for (const [year,commit] of sources) {
    for (const name of series) {
      const id = "atp_"+year+"_grand_slam_"+name;
      const row = rows.get(id);
      requirePin(row?.category==="grand_slam" && row.year===year && row.profile==="reported_present");
      const later = year===2001 && ["wimbledon","us_open"].includes(name);
      const group = later ? standard : reduced;
      group.push({id,profile_commit:commit,profile_path:"docs/data/tennis_research/seasons/"+year+
        "/profiles/grand_slam_"+name+".md"});
    }
  }
  const measure = count=>({count,percent:Math.round(count*10000/editions.length)/100});
  return {schema:"slam-tier-study.v1",status:"REVIEW_ONLY",denominator:editions.length,
    common:{main:128,sections:16,section_size:8,qualification_seeds:32},
    groups:[
      {main_seeds:16,profiles:reduced,geometry:measure(reduced.length),
        synthetic:{tested_commit:"ffd15649a892d8858f37ea1a7e48251dad74e69c",
          job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51822377674/job/160212085300"}},
      {main_seeds:32,profiles:standard,geometry:measure(standard.length),
        synthetic:{tested_commit:"c0c8f81d0c70864a85dbc8ee7719653609d57f67",edition:"synthetic-large-0-2",
          job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51838966160/job/160265035329"}}],
    unchecked_slam_profiles:editions.filter(r=>r.category==="grand_slam").length-reduced.length-standard.length,
    historical_edition_credit:measure(0)};
}

// Join each run independently. A smaller stress test must never enlarge the
// evidence carried by a matching 128-player bracket.
function savedSeatStudy(study, trials) {
  const {main,sections,section_size,qualification_seeds}=study.common;
  const seen=new Set(), matched=new Set();
  const measure=n=>({count:n,percent:Math.round(n*10000/study.denominator)/100});
  const rows=trials.map(t=>{
    requirePin(/^[0-9a-f]{40}$/.test(t.tested_commit) &&
      /^https:\/\/github\.com\/Jasmetk0\/squash-tour-beta\/actions\/runs\/\d+\/job\/\d+$/.test(t.job));
    requirePin(!seen.has(t.job));
    seen.add(t.job);
    const ints=[t.main,t.sections,t.section_size,t.main_seeds,t.qualification_seeds,t.rallies];
    requirePin(ints.every(v=>Number.isSafeInteger(v) && v>0) && t.main_seeds<=t.main &&
      t.qualification_seeds<=t.sections*t.section_size && t.sections<=t.main);
    requirePin(t.matches===t.main-1+t.sections*(t.section_size-1));
    requirePin([t.direct,t.qualified].every(n=>Number.isSafeInteger(n) && n>=0) &&
      t.qualified<=t.sections && t.direct<=t.main-t.sections &&
      t.direct+t.qualified>0 && t.direct+t.qualified<=t.sections*(t.section_size-1));
    const same=t.main===main && t.sections===sections && t.section_size===section_size &&
      t.qualification_seeds===qualification_seeds;
    const group=same && study.groups.find(g=>g.main_seeds===t.main_seeds);
    const keys=group ? group.profiles.map(p=>p.id) : [];
    for (const id of keys) matched.add(id);
    return {...t,profile_keys:keys,geometry:measure(keys.length)};
  });
  return {schema:"saved-seat-study.v1",scope:"synthetic-full-bracket-geometry-only",
    denominator:study.denominator,trials:rows,union:measure(matched.size),historical_edition_credit:measure(0)};
}

function seatTrials() {
  return [
    {main:16,sections:2,section_size:8,main_seeds:2,qualification_seeds:4,direct:1,qualified:1,
      matches:29,rallies:1643,tested_commit:"afdb5f89006e94bec86af582cd3ab457d62a7f39",
      job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51835976260/job/160255435861"},
    {main:32,sections:8,section_size:8,main_seeds:4,qualification_seeds:16,direct:6,qualified:0,
      matches:87,rallies:4689,tested_commit:"0b3b41a00d7fccdd469a6327d9616735d523a6e5",
      job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51836838016/job/160258214310"},
    {main:128,sections:16,section_size:8,main_seeds:16,qualification_seeds:32,direct:1,qualified:1,
      matches:239,rallies:12828,tested_commit:"afdb5f89006e94bec86af582cd3ab457d62a7f39",
      job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51836253878/job/160256336172"},
    {main:128,sections:16,section_size:8,main_seeds:32,qualification_seeds:32,direct:1,qualified:1,
      matches:239,rallies:12896,tested_commit:"512d5cdc1527ac303ea7879fa146984a615629fb",
      job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51934260741/job/160570088803"}
  ];
}

// Primary field only. The concurrent M32/Q32 neighbour is a workload control.
// Matching an earlier profile never grants its admission, calendar or rights.
function mixedSeatKeys(trial, editions, study, components) {
  const {main,capacity,sections,width,main_seeds,q_seeds,component}=trial;
  if (component===null) {
    const common=study.common;
    requirePin(main===common.main && capacity===main && sections===common.sections &&
      width===common.section_size && q_seeds===common.qualification_seeds);
    const group=study.groups.find(g=>g.main_seeds===main_seeds);
    requirePin(group);
    return group.profiles.map(p=>p.id);
  }
  const format=components.find(c=>c.id===component);
  requirePin(format && format.revision===1 && format.policy==="template-count.v2" &&
    format.main_entrants===main && format.main_physical_capacity===capacity &&
    format.main_seed_count===main_seeds && format.qualification_seed_count===q_seeds &&
    format.qualification_sections.length===sections && format.qualification_sections.every(n=>n===width));
  const rows=editions.filter(row=>row.qualification?.component===component);
  requirePin(rows.length>0 && rows.every(({qualification:q})=>q.revision===format.revision &&
    q.policy===format.policy && q.main===main && q.seeds===q_seeds &&
    q.sections.length===sections && q.sections.every(n=>n===width)));
  return rows.map(row=>row.id);
}

function mixedSeatEvidence(editions, study, components, trials) {
  const registered=new Set(editions.map(r=>r.id)), matched=new Set(), jobs=new Set();
  requirePin(editions.length>0 && registered.size===editions.length);
  const measure=(count,total=editions.length)=>({count,percent:Math.round(count*10000/total)/100});
  const evidence=trials.map(trial=>{
    const {main,sections,width,job,tested_commit,pair_matches,pair_rallies}=trial;
    requirePin(/^[0-9a-f]{40}$/.test(tested_commit) && !jobs.has(job) &&
      /^https:\/\/github\.com\/Jasmetk0\/squash-tour-beta\/actions\/runs\/\d+\/job\/\d+$/.test(job));
    jobs.add(job);
    // Two withdrawals after Q preserve the match count, including existing BYEs.
    const primary=main-1+sections*(width-1);
    requirePin(pair_matches===primary+59 && Number.isSafeInteger(pair_rallies) && pair_rallies>pair_matches);
    const keys=mixedSeatKeys(trial,editions,study,components);
    for(const id of keys) {
      requirePin(registered.has(id) && !matched.has(id));
      matched.add(id);
    }
    return {...trial,primary_matches:primary,profile_keys:keys,geometry:measure(keys.length)};
  });
  const by_season=[...new Set(editions.map(r=>r.year))].sort((a,b)=>a-b).map(year=>{
    const rows=editions.filter(r=>r.year===year);
    return {year,denominator:rows.length,geometry:measure(rows.filter(r=>matched.has(r.id)).length,rows.length)};
  });
  return {schema:"mixed-seat-study.v1",scope:"synthetic-frozen-replacements-geometry-only",status:"REVIEW_ONLY",
    denominator:editions.length,neighbour:{main:32,sections:4,width:8,matches:59},
    withdrawn:{direct_seed:1,qualified:1},trials:evidence,union:measure(matched.size),by_season,
    historical_edition_credit:measure(0)};
}

function mixedSeatTrials() {
  return [
    {component:"q16-main28-seed-layers",main:28,capacity:32,sections:4,width:4,main_seeds:8,q_seeds:8,
      pair_matches:98,pair_rallies:5161,tested_commit:"624d626e3f22f602ba804569801fb7c3705a0368",
      job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51972517855/job/160690436089"},
    {component:"q16-main32-seed-layers",main:32,capacity:32,sections:4,width:4,main_seeds:8,q_seeds:8,
      pair_matches:102,pair_rallies:5354,tested_commit:"bb4a48b67b5b7b721e4ed91523160a93ac3e6b1f",
      job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51974220594/job/160695796117"},
    {component:null,main:128,capacity:128,sections:16,width:8,main_seeds:16,q_seeds:32,
      pair_matches:298,pair_rallies:15914,tested_commit:"bb4a48b67b5b7b721e4ed91523160a93ac3e6b1f",
      job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51973802361/job/160694474194"},
    {component:null,main:128,capacity:128,sections:16,width:8,main_seeds:32,q_seeds:32,
      pair_matches:298,pair_rallies:16041,tested_commit:"98d1c711d9b5f19526331c8a19d85c95013e6540",
      job:"https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51972677660/job/160690936935"}
  ];
}

function coverageReport(audit, atp, packets, fingerprint, review) {
  requirePin(audit.roster_sha256===PINS.roster &&
    PINS.inputs.every((v,i)=>v===audit.source_text_sha256[i]));
  const candidates = audit.unresolved.filter(r=>r.state==="blocked").map(({id,year})=>({
    id,year,profile:id==="atp_2026_next_gen_atp_finals"?"missing":"reported_present",
  }));
  requirePin(candidates.length===1743 && candidates.filter(r=>r.profile==="missing").length===1);
  const index = seedIndex(candidates, packets, fingerprint);
  const categories = new Map(atp.entities.map(e=>[e.source_entity_id,e.payload.category_id]));
  const editions = candidates.map(row=>route(row,categories.get(row.id)??"grand_slam",index.get(row.id)));
  const result = {schema:"atp-coverage.v1",status:"REVIEW_ONLY",pins:PINS,
    not_held:audit.unresolved.filter(r=>r.state==="not_held").map(r=>r.id),
    history:historyReview(),editions,components:[]};
  for (const {id} of PINS.seeds) {
    const n = editions.filter(r=>r.qualification?.component===id).length;
    result.components.push({id,count:n,percent:Math.round(n*10000/editions.length)/100});
  }
  result.components.sort((a,b)=>b.count-a.count);
  result.slam_tier_study = slamTierStudy(editions);
  result.saved_seat_study = savedSeatStudy(result.slam_tier_study,seatTrials());
  result.mixed_seat_study = mixedSeatEvidence(editions,result.slam_tier_study,
    packets.flatMap(packet=>packet.components),mixedSeatTrials());
  result.seeded_phase_pilot = phaseSeedEvidence(editions);
  result.nomination_pilot = nominationEvidence(editions, nominationTrials());
  if (review) attachReview(result,review);
  return result;
}

function attachReview(result, plan, expectedRoster=PINS.roster) {
  requirePin(plan.roster_sha256===expectedRoster);
  const rows = new Map(result.editions.map(r=>[r.id,r]));
  const excluded = plan.unresolved.filter(r=>r.state==="not_held").map(r=>r.id);
  requirePin(JSON.stringify(excluded)===JSON.stringify(result.not_held));
  for (const packet of plan.template_packets) {
    const template = packet.payload.template;
    for (const member of packet.payload.editions) {
      const row = rows.get(member.id);
      requirePin(row && row.year===member.year);
      row.format_template = {id:template.id,version:template.version,format_sha256:template.components.format};
      row.entry_template = template.components.entry;
      row.award_template = template.components.award;
      row.ranking_policy = template.components.ranking;
      row.review = {template,packet_sha256:packet.digest,binding_sha256:member.binding_sha256,
        evidence_sha256:member.evidence_sha256,
        exceptions:plan.exception_packets.filter(e=>e.payload.edition_id===row.id).map(e=>e.digest)};
    }
  }
}

// END portable core
// BEGIN portable tests
function runSelfTests(sha256,hashBytes) {
  const tests=[];
  const check=(name,fn)=>{try { if(fn()!==true) throw Error("assertion failed");tests.push({name,pass:true}); }catch(e){tests.push({name,pass:false,error:String(e)});}};
  const reject=(name,fn,pattern)=>check(name,()=>{try{fn();}catch(e){return String(e).includes(pattern);}return false;});
  const copy=JSON.parse.bind(JSON);
  const clone=x=>copy(JSON.stringify(x));
  const occurrence=(id,year,start,end)=>({entity_kind:"tennis.calendar.occurrence.reference.v1",
    source_entity_id:id,payload:{atp_season_year:year,start_date:start,end_date:end}});
  const pressureAtp={entities:[occurrence("A",2000,"1999-12-31","2000-01-03"),
    occurrence("B",2000,"2000-01-03","2000-01-03"),occurrence("C",2000,"2000-01-04","2000-01-05"),
    occurrence("D",1999,"1999-12-31","1999-12-31")]};
  const pressureGs={inventory:[
    {occurrence_id:"G",year:2000,status:"played",main:{start:"2000-01-02",end:"2000-01-03"}},
    {occurrence_id:"U",year:2000,status:"unreviewed"},{occurrence_id:"X",year:2000,status:"cancelled"}]};
  const scopeRows=["A","B","C","D","G","U"].map(id=>({id,year:id==="D"?1999:2000}));
  const pressure=()=>calendarPressure(scopeRows,pressureAtp,pressureGs);
  check("shared last day counts, adjacent day does not",()=>{
    const p=pressure().peak_by_edition;
    return p.A===3 && p.B===3 && p.G===3 && p.C===1;
  });
  check("labels isolate years and flag dates outside the label",()=>{
    const p=pressure();
    return p.peak_by_edition.D===1 && p.seasons[1].outside_label_year===1 && p.seasons[0].year===1999;
  });
  check("undated and cancelled retain distinct meanings",()=>{
    const p=pressure();
    return p.totals.unresolved===1 && p.peak_by_edition.U===null && !("X" in p.peak_by_edition)
      && p.totals.candidates===6 && p.historical_edition_credit===0;
  });
  check("peak counts partition the dated roster",()=>{
    const p=pressure().totals.editions_by_peak;
    return p[1]===2 && p[3]===3 && !(2 in p);
  });
  reject("invalid date cannot roll forward",()=>publishedDay("2001-02-29"),"Coverage evidence");
  reject("reversed span",()=>publishedIntervals([{id:"a",year:2000}],
    {entities:[occurrence("a",2000,"2000-02-29","2000-02-28")]},{inventory:[]}),"Coverage evidence");
  reject("cancelled cannot stand in for dated data",()=>publishedIntervals([{id:"X",year:2000}],
    pressureAtp,pressureGs),"Coverage evidence");
  function slamRows() {
    return [2000,2001].flatMap(year=>["wimbledon","us_open","australian_open","roland_garros"].map(name=>
      ({id:"atp_"+year+"_grand_slam_"+name,year,category:"grand_slam",profile:"reported_present"})));
  }
  check("within-season change is keyed by edition, no inference beyond the sample",()=>{
    const rows=slamRows().reverse(), before=JSON.stringify(rows);
    const study=slamTierStudy([...rows,{id:"later",year:2002,category:"grand_slam"}]);
    const [early,late]=study.groups;
    return early.main_seeds===16 && early.profiles.length===6 && late.main_seeds===32 &&
      late.synthetic.edition==="synthetic-large-0-2" && early.synthetic.job!==late.synthetic.job &&
      late.profiles.map(r=>r.id).join(",")==="atp_2001_grand_slam_wimbledon,atp_2001_grand_slam_us_open" &&
      study.unchecked_slam_profiles===1 && study.historical_edition_credit.count===0 &&
      JSON.stringify(rows)===before;
  });
  reject("missing slam cannot silently shrink a group",()=>slamTierStudy(slamRows().slice(1)),"Coverage evidence");
  reject("duplicate slam identity",()=>slamTierStudy([...slamRows(),slamRows()[0]]),"Coverage evidence");
  for (const field of ["category","year","profile"]) {
    reject("wrong slam "+field,()=>{
      const rows=slamRows();
      rows[3][field]="unknown";
      slamTierStudy(rows);
    },"Coverage evidence");
  }
  const cohort=[{id:"synthetic:early",year:2001,qualification:{component:"q16-main28-seed-layers",
    revision:1,policy:"template-count.v2",main:28,sections:[4,4,4,4],seeds:8}},
    {id:"synthetic:outside",year:2000,qualification:null}];
  const mixedGeometry={id:"q16-main28-seed-layers",revision:1,policy:"template-count.v2",
    main_entrants:28,main_physical_capacity:32,main_seed_count:8,qualification_seed_count:8,
    qualification_sections:[4,4,4,4]};
  const mixed=mixedSeatTrials()[0];
  const runMixed=(cases,rows=cohort)=>mixedSeatEvidence(rows,slamTierStudy(slamRows()),[mixedGeometry],cases);
  check("mixed seat workload counts only the featured geometry",()=>{
    const r=runMixed([mixed]);
    return r.trials[0].primary_matches===39 && r.trials[0].pair_matches===98 &&
      r.by_season[0].geometry.count===0 && r.by_season[1].geometry.count===1 &&
      r.union.count===1 && r.union.percent===50 && r.historical_edition_credit.count===0;
  });
  for (const change of [{capacity:28},{width:8,pair_matches:114},{main_seeds:4},{q_seeds:4},
                        {pair_matches:39},{pair_rallies:0},{tested_commit:"unknown"},{job:"not a job"}]) {
    reject("mixed seat mismatch "+Object.keys(change)[0],()=>runMixed([{...mixed,...change}]),"Coverage evidence");
  }
  reject("mixed seats cannot reuse a run",()=>runMixed([mixed,mixed]),"Coverage evidence");
  reject("mixed seats cannot duplicate a key",()=>runMixed([mixed,{...mixed,job:seatTrials()[0].job}]),"Coverage evidence");
  reject("mixed seats cannot borrow another revision",()=>{
    const changed=clone(cohort);
    changed[0].qualification.revision=2;
    runMixed([mixed],changed);
  },"Coverage evidence");
  check("two mixed Slam tiers stay disjoint",()=>{
    const r=runMixed(mixedSeatTrials().filter(t=>t.component===null),slamRows());
    return r.trials.map(t=>t.geometry.count).join(",")==="6,2" && r.union.count===8 &&
      r.by_season.every(year=>year.geometry.count===4) && r.historical_edition_credit.count===0;
  });
  check("saved seats stay attached to each complete bracket and seed geometry",()=>{
    const study=slamTierStudy(slamRows());
    const trials=seatTrials();
    const [small,multiple,large]=trials;
    const r=savedSeatStudy(study,trials);
    const [a,b,c,d]=r.trials;
    return a.geometry.count===0 && b.geometry.count===0 && c.geometry.count===6 &&
      c.profile_keys.filter(id=>id.startsWith("atp_2000_")).length===4 &&
      c.profile_keys.every(id=>!id.endsWith("2001_grand_slam_us_open") && !id.endsWith("2001_grand_slam_wimbledon")) &&
      small.direct+small.qualified===2 && multiple.direct===6 && multiple.qualified===0 &&
      d.geometry.count===2 && d.profile_keys.every(id=>!c.profile_keys.includes(id)) &&
      large.direct===1 && large.qualified===1 && r.union.count===8 && r.historical_edition_credit.count===0;
  });
  check("separate executions cannot double-count or transfer a smaller field",()=>{
    const study=slamTierStudy(slamRows());
    const [a,b,t]=seatTrials();
    const r=savedSeatStudy(study,[t,{...t,job:a.job},{...t,job:b.job,qualification_seeds:16}]);
    return r.union.count===6 && r.trials[2].geometry.count===0;
  });
  for (const change of [{matches:1},{rallies:0},{qualified:17},{direct:-1},{tested_commit:"x"},{job:"x"}]) {
    reject("invalid saved seat evidence "+Object.keys(change)[0],()=>{
      savedSeatStudy(slamTierStudy(slamRows()),[{...seatTrials()[2],...change}]);
    },"Coverage evidence");
  }
  reject("one job cannot be reused for two fields",()=>{
    const [a,b]=seatTrials();
    savedSeatStudy(slamTierStudy(slamRows()),[a,{...b,job:a.job}]);
  },"Coverage evidence");
  check("chronology covers every year once",()=>historyReview().length===27 &&
    historyReview().every((r,i)=>r.year===2000+i));
  check("source dates are not applicability",()=>historyReview().every(r=>r.boundaries.every(b=>
    b.effective_from===null && b.status==="open" && (!b.observed_date || b.observed_date.startsWith(r.year+"-")))));
  check("freeze has four distinct observations and no successor default",()=>{
    const [freeze,next]=historyReview().slice(20,22);
    return freeze.boundaries.map(x=>x.kind).join(",")==="suspension,frozen-table,announcement,resumption"
      && next.boundaries[0].observed_date===null && next.special_counting.freeze===null;
  });
  const proof={id:"synthetic",revision:1,policy:"template-count.v2",exercised:true};
  const geometry={id:"synthetic:a",qualification:{component:proof.id,revision:1,policy:proof.policy}};
  check("shape counts never imply historical credit",()=>{
    const report=summarizePilot([geometry,{id:"synthetic:b",qualification:null}],[proof]);
    return report.compiled_shape.count===1 && report.played_shape.percent===50 &&
      report.historical_edition_credit.count===0 && !geometry.runtime;
  });
  check("compiled shape need not have been played",()=>{
    const report=summarizePilot([geometry],[{...proof,exercised:false}]);
    return report.compiled_shape.percent===100 && report.played_shape.count===0;
  });
  check("annual shape coverage uses each year's denominator, including zero coverage",()=>{
    const report=pilotBySeason([{id:"b",year:2001,qualification:null},{...geometry,year:2000},
      {id:"c",year:2000,qualification:null}],[proof]);
    return report.length===2 && report[0].year===2000 && report[0].denominator===2 &&
      report[0].played_shape.percent===50 && report[1].played_shape.count===0 &&
      report.every(row=>row.historical_edition_credit.count===0);
  });
  reject("wrong seed revision",()=>summarizePilot([geometry],[{...proof,revision:2}]),"Coverage evidence");
  reject("duplicate pilot evidence",()=>summarizePilot([geometry],[proof,proof]),"Coverage evidence");
  reject("duplicate pilot members",()=>summarizePilot([geometry,geometry],[proof]),"Coverage evidence");
  const trial=nominationTrials()[0];
  const sample={id:"synthetic:w",year:2001,qualification:{component:trial.id,revision:1,policy:"template-count.v2",
    main:28,sections:[4,4,4,4],seeds:8}};
  const other={id:"synthetic:none",year:2000,qualification:null};
  check("repeated nomination trials cannot multiply historical keys",()=>{
    const r=nominationEvidence([sample,other],[trial,nominationTrials()[3]]);
    return r.components.length===1 && r.any_nominations.played_shape.percent===50 &&
      r.dated_best_n.played_shape.count===1 && r.lucky_loser_order.played_shape.count===0 &&
      r.any_nominations.by_season[0].played_shape.count===0 && r.any_nominations.historical_edition_credit.count===0 &&
      !sample.entry_template && !sample.runtime;
  });
  check("separate dated and LL trials cannot earn joint evidence",()=>{
    const orderOnly={...trial,role:"main_seed"};
    const r=nominationEvidence([sample,other],[orderOnly,nominationTrials()[3]]);
    return r.dated_best_n.played_shape.count===1 && r.lucky_loser_order.played_shape.count===1 &&
      r.dated_lucky_loser_order.played_shape.count===0 &&
      r.dated_lucky_loser_by_role.main_seed.played_shape.count===0;
  });
  check("two combined LL roles still cover a single seed shape once",()=>{
    const dated=nominationTrials()[3];
    const a={...trial,best_n:dated.best_n,role:"qualification_seed"};
    const b={...dated,role:"main_entry"};
    const r=nominationEvidence([sample,other],[a,b]);
    const roles=r.dated_lucky_loser_by_role;
    return r.dated_lucky_loser_order.played_shape.percent===50 &&
      r.dated_lucky_loser_order.by_season[1].played_shape.count===1 &&
      roles.main_entry.played_shape.count===1 && roles.qualification_seed.played_shape.count===1 &&
      roles.qualification_entry.played_shape.count===0 && roles.main_seed.played_shape.count===0 &&
      Object.values(roles).every(x=>x.historical_edition_credit.count===0);
  });
  for (const [label,change] of [
    ["role",{role:"latest"}],["seed count",{seeds:4}],["reviewed capacity",{main_wc:28}],
    ["unknown version",{id:"unknown"}],["job",{job:"unsourced"}],["timeline",{best_n:[1,2]}],
  ]) reject("invalid nomination "+label,()=>nominationEvidence([sample],[{...trial,...change}]),"Coverage evidence");
  reject("altered Q section in nomination coverage",()=>nominationEvidence([
    {...sample,qualification:{...sample.qualification,sections:[2,6,4,4]}}],[trial]),"Coverage evidence");
  reject("duplicate trial",()=>nominationEvidence([sample],[trial,trial]),"Coverage evidence");
  const sourceLine="| [`atp_2024_synthetic`](local) | synthetic | — | — | — | OPEN E · ✓ ✓ * ? ✓ * ✓ ✓ * | — | prior-year Q |";
  check("calendar year does not imply Run crossing",()=>{
    const row=parseCrosswalkRow(sourceLine);
    return row.evidence.run_boundary===null && row.evidence.qualification_evidence==="prior_calendar_year" &&
      row.evidence.missing.join("")==="E" && row.evidence.gates.Z==="qualified";
  });
  reject("incomplete research labels",()=>parseCrosswalkRow(sourceLine.replace(" * ?"," ?")),"Coverage evidence");
  reject("masked missing input",()=>parseCrosswalkRow(sourceLine.replace("OPEN E","N*")),"Coverage evidence");
  const paths=["a","s","q","x"], ll={status:"observed_only",topics:["ll"]};
  function syntheticProfile(q, mark="✓") {
    return '<!-- tennis-profile {"coverage":"|||||||'+mark+'|"} -->\n### D structure\n- Main 32 míst\n- Q '+q;
  }
  const structure=(main,q)=>syntheticProfile(q).replace("32 míst",main);
  check("field size distinguishes grid from attendance",()=>
    openingPair(structure("64pozicový pavouk, 56 hráčů","56 pozic")).join("/")==="56/56" &&
    openingPair(structure("64 pozic, 64 hráčů","32 míst")).join("/")==="64/32" &&
    openingPair(structure("64 pozic","32 míst"))===null);
  check("uncertain or duplicated structure is separate",()=>
    openingPair(syntheticProfile("32 míst","?"))===null &&
    openingPair(syntheticProfile("32 míst")+"\n- Q 16 míst")===null &&
    openingPair(syntheticProfile("32 míst")+"\n### D structure")===null &&
    openingPair(syntheticProfile("32 míst")+"\n- Main 56 míst")===null);
  check("round, doubles and long numbers do not select a field",()=>
    openingPair(structure("48 hráčů","24 míst. Q1 závěr.")).join("/")==="48/24" &&
    openingPair(structure("48 hráčů","240 míst"))===null &&
    openingPair(structure("48 hráčů","čtyřhra 24 míst"))===null);
  const studyRows=[
    {edition_id:"e2",pair:[32,32],signal:"paired_counts",source_sha256:sha256("two")},
    {edition_id:"e1",pair:[32,32],signal:"position_wording",source_sha256:sha256("one")},
    {edition_id:"e3",signal:"reconcile-structure",source_sha256:sha256("three")},
  ];
  const sizeIndex=rows=>openingResearchIndex(rows,sha256);
  check("private exact keys include unresolved once and preserve ordering",()=>{
    const r=sizeIndex(studyRows);
    return JSON.stringify(r)===JSON.stringify(sizeIndex([...studyRows].reverse())) &&
      r.edition_count===3 && r.separate.length===1 && r.separate[0].payload.row.edition_id==="e3" &&
      r.batches.length===1 && r.batches[0].payload.members.map(x=>x.edition_id).join(",")==="e1,e2" &&
      r.historical_edition_credit===0;
  });
  check("review checks follow the entire research batch",()=>{
    const a=sizeIndex(studyRows), b=sizeIndex(studyRows.slice(1)), c=clone(studyRows);
    c[0].source_sha256=sha256("changed");
    return a.checks.length===1 && a.checks[0].payload.edition_id==="e1" &&
      a.checks[0].payload.research_size_sha256===a.batches[0].digest &&
      a.checks[0].digest!==b.checks[0].digest &&
      a.checks[0].digest!==sizeIndex(c).checks[0].digest;
  });
  reject("research references are not approvals",()=>
    compareReviewReferences({template_packets:[],exception_packets:[]},
      [{kind:"research-size",digest:sizeIndex(studyRows).batches[0].digest}]),"unknown kind");
  reject("no double count across group and single",()=>sizeIndex([
    ...studyRows,{...studyRows[2],edition_id:"e1"}]),"Coverage evidence");
  check("Finals cannot inherit an ordinary Q",()=>{
    const row=openingResearchRow({id:"f",category:"atp_finals"},syntheticProfile("32 míst"),
      new Map(),null,sha256);
    return !row.pair && row.signal==="finals-format-and-race";
  });
  reject("Slam needs an exact study reference",()=>openingResearchRow(
    {id:"s",category:"grand_slam"},null,new Map(),null,sha256),"Coverage evidence");
  check("nominal capacity alone never establishes 32 actual entrants",()=>
    nominal32(syntheticProfile("32 míst, 16/8/4"))==="needs_occupancy_review" &&
    nominal32(syntheticProfile("32 míst, 32 hráčů"))==="reported_full" &&
    nominal32(syntheticProfile("32/32"))==="reported_full" &&
    nominal32(syntheticProfile("320 míst, 32 hráčů"))===null &&
    nominal32(syntheticProfile("32 míst, 32 hráčů","?"))===null);
  const paired=syntheticProfile("32/32, osm seedů, čtyři sekce po osmi, bez BYE")
    .replace("Main 32 míst","Main 32 míst, 32 hráčů, 8 nasazených, 0 BYE");
  check("independent Main and Q count signals",()=>openingSeedSignal(paired)==="paired_counts");
  check("seed positions alone are separate",()=>openingSeedSignal(
    paired.replace("8 nasazených","osm seedových pozic"))==="position_wording");
  check("a role missing its own count stays open",()=>openingSeedSignal(
    paired.replace("osm seedů","osm hráčů")+". 8 seedů")==="review");
  check("a longer number cannot stand for eight",()=>openingSeedSignal(
    paired.replace("8 nasazených","18 nasazených"))==="review");
  check("ambiguous section or BYE stays open",()=>openingSeedSignal(
    paired.replace("po osmi","po 80"))==="review" && openingSeedSignal(
    paired.replace("0 BYE","10 BYE"))==="review");
  check("no occupancy extrapolation from Q size",()=>openingSeedSignal(
    paired.replace("32/32","32 míst"))===null);
  check("partial gate and uncertainty are not affirmative",()=>openingSeedSignal(
    paired.replace("✓","?"))===null && openingSeedSignal(paired+"?")==="review");
  function pairedStudyFixture() {
    const rows=[],files=[];
    for(let i=0;i<14;i++){
      const label="synthetic_"+i;
      const metadata=JSON.stringify({coverage:"| 2000 | "+label+" | ✓ | ? | ? | ? | ✓ | ? | ? | ? | ✓* | ROZPRACOVÁNO |"});
      const text=paired.replace(/^<!-- tennis-profile .+ -->/, "<!-- tennis-profile "+metadata+" -->");
      rows.push({edition_id:"atp_2000_"+label,category:"atp_international_series",
        pair:[32,32],signal:"paired_counts",source_sha256:sha256(text)});
      files.push([label+".md",text]);
    }
    rows.push({edition_id:"atp_2000_position",category:"atp_international_series",
      pair:[32,32],signal:"position_wording",source_sha256:sha256("position only")});
    const screen={groups:{paired_counts:rows.slice(0,14).map(r=>r.edition_id)},
      comparator:{...OPENING_SEED_COMPARATOR}};
    return {rows,files,screen};
  }
  function pairedStudy(change=()=>{}) {
    const f=pairedStudyFixture();change(f);
    return openingPairedComponentStudy(sizeIndex(f.rows),f.screen,f.files,sha256);
  }
  check("paired study exact 14 only, no complete component",()=>{
    const r=pairedStudy();
    return r.scope.payload.members.length===14 && !r.scope.payload.members.some(m=>m.edition_id.endsWith("position")) &&
      r.artifacts.length===2 && r.artifacts.every(p=>p.payload.kind==="research-component" &&
        p.payload.scope_sha256===r.scope.digest && p.digest===fingerprint(p.payload,sha256)) &&
      r.artifacts[0].payload.observations.qualification_sections.join(",")==="8,8,8,8" &&
      r.artifacts[1].payload.observations.reported_qualification_seed_count===8 &&
      r.complete_template_components===0 && r.historical_edition_credit===0 &&
      r.queue.length===7 && r.queue.filter(x=>x.state==="blocked").length===5;
  });
  check("paired study source marker meanings are preserved",()=>{
    const r=pairedStudy();return r.gates.I["plain-check"]===14 &&
      r.gates.D["plain-check"]===14 && r.gates.T.unresolved===14 &&
      r.gates.Z["qualified-check"]===14 && r.gates.Z["plain-check"]===0;
  });
  check("paired study input ordering immaterial",()=>canonical(pairedStudy())===
    canonical(pairedStudy(f=>{f.rows.reverse();f.files.reverse();f.screen.groups.paired_counts.reverse();})));
  reject("paired study same-count substitution",()=>pairedStudy(f=>{
    f.screen.groups.paired_counts[0]="atp_2000_position";
  }),"Coverage evidence");
  reject("paired study omitted member",()=>pairedStudy(f=>f.rows.shift()),"Coverage evidence");
  reject("paired study duplicate member",()=>pairedStudy(f=>{
    f.screen.groups.paired_counts[0]=f.screen.groups.paired_counts[1];
  }),"Coverage evidence");
  reject("paired study changed source bytes",()=>pairedStudy(f=>{
    f.files[0][1]+="\nchanged";
  }),"Coverage evidence");
  reject("paired study source cannot be omitted",()=>pairedStudy(f=>f.files.shift()),"Coverage evidence");
  reject("paired study duplicate source name",()=>pairedStudy(f=>f.files.push(f.files[0])),"duplicate");
  reject("paired study changed geometry",()=>pairedStudy(f=>{f.rows[0].pair=[32,16];}),"Coverage evidence");
  reject("paired study changed source seed role",()=>pairedStudy(f=>{
    f.files[0][1]=f.files[0][1].replace("8 nasazených","osm seedových pozic");
    f.rows[0].source_sha256=sha256(f.files[0][1]);
  }),"Coverage evidence");
  reject("paired study wrong comparator",()=>pairedStudy(f=>{f.screen.comparator.main_seeds=16;}),"Coverage evidence");
  reject("paired study rejects unknown gate mark",()=>pairedStudy(f=>{
    f.files[0][1]=f.files[0][1].replace(" | ? |"," | unknown |");
    f.rows[0].source_sha256=sha256(f.files[0][1]);
  }),"Coverage evidence");
  check("paired study changed verified source changes scope and both artifact hashes",()=>{
    const a=pairedStudy(),b=pairedStudy(f=>{
      f.files[0][1]=f.files[0][1].replace(" | ✓* |"," | ✓ |");
      f.rows[0].source_sha256=sha256(f.files[0][1]);
    });
    return a.scope.digest!==b.scope.digest && a.artifacts.every((p,i)=>p.digest!==b.artifacts[i].digest);
  });
  reject("paired research artifact cannot be an approval reference",()=>{
    const r=pairedStudy();return compareReviewReferences({template_packets:[],exception_packets:[]},
      [{kind:r.artifacts[0].payload.kind,digest:r.artifacts[0].digest}]);
  },"unknown kind");
  check("paired research never promotes original roster",()=>{
    const f=pairedStudyFixture(),index=sizeIndex(f.rows);
    openingPairedComponentStudy(index,f.screen,f.files,sha256);
    const plan=buildReviewPlan(openingReviewInput(index,sha256),sha256);
    return plan.coverage[0].blocked===15 && plan.template_packets.length===0 &&
      plan.exception_packets.length===0;
  });
  const shortProfile=syntheticProfile("32 pozic. Skutečně 26 hráčů.");
  check("actual Q attendance separated from nominal capacity",()=>
    openingShortSignal(shortProfile)?.players===26 && openingShortSignal(paired)===null &&
    openingShortSignal(syntheticProfile("32 míst, 16/8/4"))===null);
  check("short Q source strength remains distinct",()=>
    openingShortSignal(syntheticProfile("32. Rekonstrukce 27 obsazených míst."))?.source==="reconstruction" &&
    openingShortSignal(syntheticProfile("32. Skutečnost dle přepisu: 31 hráčů."))?.source==="transcription");
  check("short Q evidence outside the selected field is ignored",()=>
    openingShortSignal(syntheticProfile("32. Skutečně 25 hráčů.","?"))===null &&
    openingShortSignal(syntheticProfile("32.\n- Other. Skutečně 25 hráčů."))===null &&
    openingShortSignal(syntheticProfile("32.\n### E extra\nSkutečně 25 hráčů."))===null);
  check("ambiguous and out-of-scope short fields stay open",()=>
    openingShortSignal(shortProfile+" Skutečně 25 hráčů.")===null &&
    [8,16,32,125].every(n=>openingShortSignal(shortProfile.replace("26",String(n)))===null));
  const shortFiles=[["a.md",shortProfile],["b.md",shortProfile.replace("26","30")],["c.md",paired]];
  const shortCut=openingShortScreen(shortFiles,["atp_2000_a","atp_2000_b"]);
  check("an untested short count has no matching job",()=>
    shortCut.by_id.atp_2000_b.same_size_synthetic_job===null &&
    shortCut.by_id.atp_2000_b.reported_or_reconstructed===30);
  check("short-field comparison never assigns a template",()=>shortCut.historical_edition_credit===0 &&
    Object.keys(shortCut.by_id).length===2 && Object.values(shortCut.by_id).every(
      row=>row.initial_bye_authority===null && row.assignment===null));
  reject("missing short profile",()=>openingShortScreen(shortFiles,["atp_2000_missing"]),"Coverage evidence");
  const localRow={id:"atp_2000_synthetic",year:2000,profile:"reported_present"};
  const filePin=sha256(JSON.stringify([["synthetic.md",sha256("abc\n")]]));
  check("profile pin permits only line-ending normalization",()=>
    openingFiles([localRow],()=>"abc\r\n",sha256,filePin)[0][1]==="abc\n");
  reject("altered private profile",()=>openingFiles([localRow],()=>"ABC\n",sha256,filePin),"Coverage evidence");
  reject("duplicate internal key",()=>openingFiles([localRow,localRow],()=>"abc\n",sha256,filePin),"Coverage evidence");
  reject("path traversal never reaches a reader",()=>openingFiles([{...localRow,id:"atp_2000_../x"}],
    ()=>{throw Error("path read");},sha256,filePin),"Coverage evidence");
  check("coexistence of optional pinned inputs",()=>{
    const args=[...paths,"review","--profiles-2000","source","--admission","r","--crosswalk","m"];
    const cli=coverageInputs(args);
    return cli.paths.length===5 && cli.options.size===3 && cli.options.get("--profiles-2000")==="source";
  });
  check("old coverage invocation",()=>coverageInputs([...paths,"review"]).paths.length===5);
  check("parent roster path",()=>coverageInputs([...paths,"--parent-roster","parent"]).options.get("--parent-roster")==="parent");
  check("W52 reference selection with parent",()=>coverageInputs([...paths,"--w52-reference","2000-2001","--parent-roster","p"]).options.get("--w52-reference")==="2000-2001");
  check("Slam profile directory with pinned W52 reference",()=>coverageInputs([...paths,"--parent-roster","p","--w52-reference","2000-2001","--slam-profiles","dir"]).options.get("--slam-profiles")==="dir");
  reject("Slam profiles require W52 reference",()=>coverageInputs([...paths,"--parent-roster","p","--slam-profiles","dir"]),"Coverage evidence");
  reject("missing Slam profile path",()=>coverageInputs([...paths,"--parent-roster","p","--w52-reference","2000-2001","--slam-profiles"]),"Coverage evidence");
  reject("duplicate Slam profile path",()=>coverageInputs([...paths,"--parent-roster","p","--w52-reference","2000-2001","--slam-profiles","d","--slam-profiles","e"]),"Coverage evidence");
  reject("W52 reference requires parent",()=>coverageInputs([...paths,"--w52-reference","2000-2001"]),"Coverage evidence");
  reject("W52 reference refuses unknown selection",()=>coverageInputs([...paths,"--parent-roster","p","--w52-reference","2001-2002"]),"Coverage evidence");
  reject("duplicate W52 reference",()=>coverageInputs([...paths,"--parent-roster","p","--w52-reference","2000-2001","--w52-reference","2000-2001"]),"Coverage evidence");
  check("parent roster with opening options",()=>coverageInputs([...paths,"--parent-roster","p","--review-2000","r","--profiles-2000","source"]).options.size===3);
  reject("duplicate parent roster path",()=>coverageInputs([...paths,"--parent-roster","p","--parent-roster","q"]),"Coverage evidence");
  reject("missing parent roster path",()=>coverageInputs([...paths,"--parent-roster"]),"Coverage evidence");
  const topicsIndex=new Map([[2024,{topics:{se:"conflict",le:"gap"}}]]);
  const notices=[{years:[2024],topics:["se","le"],id:"shared"},
    {years:[2024],topics:["le"],id:"other"},{years:[2025],topics:["se"],id:"later"}];
  const queued=(category,id)=>({id,reservation_review:reservationQueue({category,year:2024},topicsIndex,notices)});
  const regular=queued("ordinary","a");
  check("reservation boundary applies to season and topic only",()=>
    regular.reservation_review.topics.se.open_boundaries.join()==="shared" &&
    regular.reservation_review.topics.le.open_boundaries.join()==="shared,other");
  check("conflicting SE and gap in LE do not imply zero places",()=>
    regular.reservation_review.topics.se.season_status==="conflict" &&
    regular.reservation_review.topics.le.season_status==="gap" && regular.reservation_review.quota===null);
  check("separate competitions do not inherit ordinary reservations",()=>
    ["grand_slam","atp_finals","next_gen_finals"].every(c=>
      Object.keys(queued(c,c).reservation_review.topics).length===0));
  check("reservation review counts each edition once across topics",()=>{
    const r=reservationSummary([regular,queued("grand_slam","b")]);
    return r.any_boundary_review.count===1 && r.any_boundary_review.percent===50 &&
      r.by_topic.le.boundary_review.length===2 && r.historical_edition_credit.count===0;
  });
  reject("no incomplete topic route",()=>reservationQueue({year:2001},topicsIndex,notices),"Coverage evidence");
  reject("no duplicate review key",()=>reservationSummary([regular,regular]),"Coverage evidence");
  const sourceYear={sources:["a","b"]};
  const admissionBoundaries=[
    {id:"one",years:[2024],topics:["ll","ordinary"],evidence:["a"]},
    {id:"two",years:[2024],topics:["ordinary"],evidence:["annual"]},
    {id:"gs",years:[2024],topics:["ll"],evidence:["annual"],classification:"observed_gs_case_not_general_atp_rule"},
    {id:"past",years:[2023],topics:["ll"],evidence:["annual"]},
  ];
  const questionRow=(id,category="ordinary")=>({id,admission_research:
    admissionQuestions({id,year:2024,category},sourceYear,admissionBoundaries)});
  const firstQuestion=questionRow("a"),secondQuestion=questionRow("b");
  check("annual status is broader than an exact source",()=>
    firstQuestion.admission_research.questions[0].source_key_match &&
    secondQuestion.admission_research.source_listed &&
    secondQuestion.admission_research.questions.every(q=>!q.source_key_match));
  check("no Slam observation or other year in ordinary questions",()=>
    firstQuestion.admission_research.questions.map(q=>q.boundary).join()==="one,two");
  check("no annual questions inherited by separate events",()=>
    ["grand_slam","atp_finals","next_gen_finals"].every(c=>
      !questionRow("a",c).admission_research.questions.length));
  const inputs={topics:["ll","ordinary","pr"],sources:[{id:"atp_unknown"}],boundaries:admissionBoundaries};
  check("same candidate counted once across topics and sources",()=>{
    const report=admissionQueue([{...firstQuestion,qualification:{status:"component_proposal_only"}},
      secondQuestion,questionRow("c","grand_slam")],inputs);
    return report.union.year_topic.count===2 && Math.abs(report.union.year_topic.percent - 66.67) < 1e-10 &&
      report.union.source_key.count===1 && report.union.seed_proposal.count===1 &&
      report.by_topic[2].year_topic.count===0 && report.historical_edition_credit.count===0 &&
      report.unmatched_source_keys.join()==="atp_unknown";
  });
  reject("cited key missing from the annual index",()=>admissionQuestions(
    {year:2024,id:"a"},{sources:[]},admissionBoundaries),"Coverage evidence");
  reject("ambiguous admission queue key",()=>admissionQueue([firstQuestion,firstQuestion],inputs),"Coverage evidence");
  reject("ambiguous admission boundary",()=>admissionQueue([firstQuestion],
    {...inputs,boundaries:[...admissionBoundaries,admissionBoundaries[0]]}),"Coverage evidence");
  check("both research files",()=>coverageInputs([...paths,"--admission","r","--crosswalk","m"]).options.size===2);
  reject("duplicate routing file",()=>coverageInputs([...paths,"--admission","r","--admission","s"]),"Coverage evidence");
  reject("missing metadata path",()=>coverageInputs([...paths,"--admission"]),"Coverage evidence");
  reject("routing digest mismatch",()=>attachAdmission({},"{}",sha256),"Coverage evidence");
  reject("unclassified topic omitted",()=>topicRoutes(["se","ll"],[ll]),"Coverage evidence");
  reject("topic counted twice",()=>topicRoutes(["ll"],[ll,ll]),"Coverage evidence");
  check("observation stays observation",()=>topicRoutes(["ll"],[ll]).ll==="observed_only");
  check("no annual policy assigned to slams or finals",()=>["grand_slam","atp_finals","next_gen_finals"]
    .every(category=>entryResearchScope({category}).startsWith("separate_")));
  reject("unreviewed crosswalk text",()=>attachCrosswalk({editions:[]},sourceLine,sha256),"Coverage evidence");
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
  const openingIndex=sizeIndex(studyRows);
  const openingDraft=()=>openingReviewInput(openingIndex,sha256);
  function localPlan(change) {
    const input=openingDraft();
    change(input);
    return openingProposal(openingIndex,input,sha256);
  }
  check("all size candidates and singles start blocked",()=>{
    const p=localPlan(()=>{});
    return p.coverage[0].blocked===3 && !p.template_packets.length && !p.exception_packets.length;
  });
  check("exact single-season subset with a separate exception and an unresolved row",()=>{
    const p=localPlan(input=>{
      const f=fixture();
      input.templates=f.templates;
      for (let i=0;i<2;i++) input.bindings[i]={...f.bindings[i],edition_id:input.bindings[i].edition_id};
    });
    return p.coverage[0].review_candidate===2 && p.unresolved[0].id==="e3" &&
      p.template_packets.length===1 && p.template_packets[0].payload.editions.length===2 &&
      p.exception_packets.length===1 && p.exception_packets[0].payload.edition_id==="e2" &&
      p.exception_packets[0].payload.template_packet_sha256===p.template_packets[0].digest;
  });
  reject("opening blocked evidence cannot be replaced",()=>localPlan(input=>{
    input.bindings[0].evidence_sha256=h("unrelated");
  }),"Coverage evidence");
  reject("opening blocked triage cannot be replaced",()=>localPlan(input=>{
    input.bindings[0].reason_codes=["unrelated"];
  }),"Coverage evidence");
  reject("opening blocked triage cannot be removed",()=>localPlan(input=>{
    input.bindings[0].reason_codes.pop();
  }),"Coverage evidence");
  check("opening blocked triage order is immaterial",()=>localPlan(input=>{
    input.bindings[0].reason_codes.reverse();
  }).coverage[0].blocked===3);
  reject("same-size substituted roster",()=>localPlan(input=>{
    input.expected_editions[1].id=input.bindings[1].edition_id="substitute";
  }),"Coverage evidence");
  reject("cannot silently exclude a played candidate",()=>localPlan(input=>{
    input.bindings[0].state="not_held";
  }),"Coverage evidence");
  reject("old evidence scope",()=>localPlan(input=>{input.scope.id="stale";}),"Coverage evidence");
  reject("whole inventory and opening overlay cannot mix",()=>coverageInputs(
    [...paths,"review","--profiles-2000","source","--review-2000","other"]),"Coverage evidence");
  reject("opening review needs the checked source",()=>coverageInputs(
    [...paths,"--review-2000","other"]),"Coverage evidence");
  check("opening review path without global review",()=>coverageInputs(
    [...paths,"--review-2000","other","--profiles-2000","source"]).options.get("--review-2000")==="other");
  // Synthetic exact byte store; no external/historical source is required.
  const byteStore=()=>{
    const store=new Map();
    const add=bytes=>{const hash=hashBytes(bytes);store.set(hash,bytes);return hash;};
    const input=fixture();
    const ascii=text=>Uint8Array.from(text,c=>c.charCodeAt(0));
    const binary=add(Uint8Array.from([0,255,1,128,10]));
    const shared=add(ascii("shared artifact"));
    for (const template of input.templates) {
      template.template_sha256=shared;
      for (const key of COMPONENTS) template.components[key]=shared;
    }
    for (const binding of input.bindings) {
      binding.evidence_sha256=shared;
      if (binding.state!=="review_candidate") continue;
      binding.binding_sha256=binary;
      for (const ex of binding.exceptions) {
        ex.change_sha256=add(ascii("exception change"));
        ex.evidence_sha256=add(ascii("exception evidence"));
      }
    }
    return {input,store,binary,shared};
  };
  function byteAudit(change=()=>{}) {
    const f=byteStore();change(f);
    return verifyReviewArtifacts(f.input,hash=>{
      if(!f.store.has(hash))throw Error("missing");
      return f.store.get(hash);
    },hashBytes,sha256);
  }
  check("artifact audit deduplicates reads, counts references and preserves status",()=>{
    const f=byteStore(),seen=new Set();
    const result=verifyReviewArtifacts(f.input,hash=>{
      if(seen.has(hash))throw Error("duplicate read");
      seen.add(hash);return f.store.get(hash);
    },hashBytes,sha256);
    return result.artifact_count===4 && seen.size===4 && result.reference_count===26 &&
      result.references_by_role["component:ranking"]===2 &&
      result.references_by_role["blocked:evidence"]===1 &&
      result.references_by_role["not_held:evidence"]===1 &&
      result.status==="ARTIFACT_BYTES_VERIFIED_ONLY" && !result.approval_authority &&
      !result.rights_verified && !result.runtime_verified;
  });
  reject("missing artifact fails closed",()=>byteAudit(f=>f.store.delete(f.shared)),"artifact unavailable");
  reject("different bytes fail closed",()=>byteAudit(f=>f.store.set(f.binary,Uint8Array.from([0,255,2,128,10]))),"artifact SHA-256 mismatch");
  reject("text is not byte evidence",()=>byteAudit(f=>f.store.set(f.binary,"not bytes")),"artifact bytes required");
  reject("bad roster is rejected before artifact access",()=>{
    const f=byteStore();f.input.bindings.pop();
    verifyReviewArtifacts(f.input,()=>{throw Error("unexpected access");},hashBytes,sha256);
  },"missing edition");
  check("artifact audit for blocked-only inventory is not approval",()=>{
    const f=byteStore();
    f.input.templates=[];
    f.input.bindings=f.input.bindings.map(b=>({edition_id:b.edition_id,state:"blocked",
      evidence_sha256:f.shared,reason_codes:["review-only"]}));
    const r=verifyReviewArtifacts(f.input,hash=>f.store.get(hash),hashBytes,sha256);
    return r.artifact_count===1 && r.reference_count===5 && !r.approval_authority;
  });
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
  function joined() {
    const report={editions:[{id:"synthetic:a",year:2090},{id:"synthetic:b",year:2090},
      {id:"synthetic:c",year:2091},{id:"synthetic:d",year:2091}],not_held:["synthetic:e"]};
    return report;
  }
  check("review overlay keeps exceptions separate",()=>{
    const report=joined();
    attachReview(report,base,base.roster_sha256);
    const [a,b,c,d]=report.editions;
    return a.review.packet_sha256===b.review.packet_sha256 &&
      a.review.exceptions.length===0 && b.review.exceptions[0]===base.exception_packets[0].digest &&
      c.review.packet_sha256!==a.review.packet_sha256 && !d.review && !b.approval;
  });
  reject("wrong roster cannot overlay",()=>attachReview(joined(),base),"Coverage evidence");
  reject("changed cancellation cannot overlay",()=>attachReview({...joined(),not_held:[]},base,base.roster_sha256),"Coverage evidence");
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
const hashBytes = bytes => createHash("sha256").update(bytes).digest("hex");
const read = path => readFileSync(path,"utf8");
const [mode, ...args] = process.argv.slice(2);
try {
  let result;
  if (mode==="--self-test" && !args.length) {
    result=runSelfTests(sha256,hashBytes);
    const evidenceTests=runOpeningSourceEvidenceTests(sha256,fingerprint,publishedDay);
    const geometryTests=runOpeningGeometryEvidenceTests(sha256,fingerprint,openingPair,openingGateMarkers);
    const parentTests=runAtpParentRosterEvidenceTests(sha256,fingerprint,parseReviewJson,publishedDay);
    const w52Tests=runW52ReferenceReviewTests(sha256,fingerprint,publishedDay);
    const slamTests=runSlamSourceComponentTests(sha256,fingerprint,canonical,parseReviewJson);
    result={passed:result.passed+evidenceTests.passed+geometryTests.passed+parentTests.passed+w52Tests.passed+slamTests.passed,
      total:result.total+evidenceTests.total+geometryTests.total+parentTests.total+w52Tests.total+slamTests.total,
      tests:[...result.tests,...evidenceTests.tests,...geometryTests.tests,...parentTests.tests,...w52Tests.tests,...slamTests.tests]};
    if(result.passed!==result.total)process.exitCode=1;
  } else if(mode==="plan" && args.length===1) {
    result=buildReviewPlan(parseReviewJson(read(args[0])),sha256);
  } else if(mode==="verify-artifacts" && args.length===2) {
    const input=parseReviewJson(read(args[0]));
    result=verifyReviewArtifacts(input,hash=>readFileSync(join(args[1],hash)),hashBytes,sha256);
  } else if(mode==="compare" && args.length===2) {
    const plan=buildReviewPlan(parseReviewJson(read(args[0])),sha256);
    result=compareReviewReferences(plan,parseReviewJson(read(args[1])));
    if(result.missing.length||result.stale_or_unknown.length)process.exitCode=1;
  } else if(mode==="coverage-atp") {
    const {paths,options} = coverageInputs(args);
    const [a,s,q,x,review] = paths.map(path=>read(path).replaceAll("\r\n","\n"));
    requirePin(sha256(q)==="4e6a44133bd523985acb575ad319d60ceb452dfbb74f6a8119eb9544f796c0b7" &&
      sha256(x)==="02a4b0e2fb207c8b176e7fb8315ac65cf49060bba347d37ffcf83a7b1952bd34");
    const atp=parseReviewJson(a);
    result=coverageReport(auditAtpRoster(a,s,sha256,true), atp,
      [parseReviewJson(q),parseReviewJson(x)],value=>fingerprint(value,sha256),
      review===undefined ? null : buildReviewPlan(parseReviewJson(review),sha256));
    result.calendar_pressure=calendarPressure(result.editions,atp,parseReviewJson(s));
    for (const [option,attach] of [["--crosswalk",attachCrosswalk],["--admission",attachAdmission]]) {
      if (options.has(option)) attach(result,read(options.get(option)).replaceAll("\r\n","\n"),sha256);
    }
    if (options.has("--profiles-2000")) {
      const directory=options.get("--profiles-2000");
      result.opening_qualification_review=openingReview(result,name=>read(directory+"/"+name),sha256,
        (study,files)=>{
          const evidence=auditOpeningSourceEvidence(study,files,atp,PINS.inputs[0],sha256,fingerprint,publishedDay);
          requirePin(fingerprint(evidence,sha256)==="25841e408686aed1ab754c86997739cca7b576ad211ffa173cbc979f48228d69");
          return evidence;
        },(index,files)=>{
          const evidence=auditOpeningGeometryEvidence(index,files,
            "1551efbe9883d9b511ddb6b5d6868db662425e1d0d8394fa9d270efd1493840d",
            sha256,fingerprint,openingPair,openingGateMarkers);
          requirePin(fingerprint(evidence,sha256)==="b569071e297c6cda15b94b52489986863eae85683ab9f0bcf8fc860374fcdc66");
          return evidence;
        });
      const index=result.opening_qualification_review.size_review;
      result.opening_review_input=openingReviewInput(index,sha256);
      if (options.has("--review-2000")) {
        const input=parseReviewJson(read(options.get("--review-2000")));
        result.opening_review_plan=openingProposal(index,input,sha256);
      }
    }
    if(options.has("--parent-roster")){
      const parentText=read(options.get("--parent-roster")).replaceAll("\r\n","\n");
      const evidence=auditAtpParentRoster(parentText,a,
        "0f7c524c8f0f4a6b9e4cf731d318b53422d0b14b9a2ddb8373db24c2bd7c4639",PINS.inputs[0],
        sha256,fingerprint,parseReviewJson,publishedDay);
      requirePin(fingerprint(evidence,sha256)==="0f10541f8b74ce3a59937aaff35c7b06bae8b4a9efb88791ac797b5ec535377b");
      const independentNotHeld=parseReviewJson(s).inventory.filter(row=>row.year>=2000&&row.year<=2026&&
        row.status==="cancelled").map(row=>row.occurrence_id);
      result.parent_roster_overlay=verifyAtpParentRosterOverlay(evidence,result,independentNotHeld,sha256,fingerprint);
      result.parent_roster_evidence=evidence;
    }
    if(options.has("--w52-reference")){
      const evidence=buildW52ReferenceReview(result,atp,parseReviewJson(s),PINS.inputs[0],PINS.inputs[1],
        sha256,fingerprint,publishedDay,options.get("--w52-reference"));
      requirePin(fingerprint(evidence,sha256)==="a945cedbaf43a2b582a9def3addcdb780b50772ef84e15db90a43ca0ab36ae51");
      result.w52_reference_review=evidence;
    }
    if(options.has("--slam-profiles")){
      const directory=options.get("--slam-profiles");
      const evidence=buildSlamSourceComponents(result,path=>read(directory+"/"+path).replaceAll("\r\n","\n"),
        sha256,fingerprint,canonical,parseReviewJson);
      requirePin(fingerprint(evidence,sha256)==="a428be78b13c11e8a5100e695068c10052585d982c5b6bb977cdc22ea803ae2d");
      result.slam_source_components=evidence;
    }
  } else if(mode==="audit-atp-roster" && args.length===2) {
    result=auditAtpRoster(read(args[0]),read(args[1]),sha256);
  } else {
    throw new Error("Usage: node sport_template_review.mjs --self-test | plan INPUT.json | compare INPUT.json REFERENCES.json | verify-artifacts INPUT.json DIRECTORY | audit-atp-roster ATP_CALENDAR.json GS_CALENDAR_EVIDENCE.json | coverage-atp ATP GS Q16 EXTENSION [REVIEW] [--crosswalk MARKDOWN] [--admission JSON] [--profiles-2000 DIRECTORY [--review-2000 INPUT]] [--parent-roster PARENT.json] [--w52-reference 2000-2001] [--slam-profiles DIRECTORY]");
  }
  console.log(JSON.stringify(result,null,2));
} catch(error) {
  console.error(String(error));
  process.exitCode=2;
}
