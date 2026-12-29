# Universal sports template projection contract · 17 December 2026

**Executed synthetic, data-only acceptance fixture; not a new tournament runtime.** Companion to [shared versioned rule model](ATP_GEN2_RULE_MODEL_AND_INTEGRATION.md), [synthetic temporal binding](ATP_SYNTHETIC_BINDING_CONTRACT.md) and [package acceptance](PHASE9_GEN2_PACKAGE_ACCEPTANCE.md). Source inspected at buuk `fa4cd02dc5227768f75b3d12d3501a40ded30a68`; assignment/Master v90 at #2256 `d1d818c1651e91d6c3361d3aa2c7a363ab3529d3`; owner decision ATP full 2000–2026. Codex #2259/Phase10b retains all native runtime work. No edit to production packages, source research, shared domain, tests, CI or other branches; no match/season execution. Every shape below is independently chosen synthetic test input; not a copied real event, a proposed historical conversion, or a cleared ATP profile. IP-02 remains blocked. No combined historical dataset.

## 1. Decision proposed: reuse sport-independent primitives, not one program per category/event

The central engine already owns most format machinery. We should **bind immutable versions of reusable format, Entry, ranking and scheduling policies to edition facts**, not implement ATP250/500/1000/Grand Slam/Finals as separate execution engines. The same geometry can be used in several categories or historical periods and in FAX, PSA or FIFA-inspired squash. A category label is never enough to infer geometry or awards.

| Layer | Reused by | Independently versioned contents | What must never be inferred |
|---|---|---|---|
| FormatTemplate | Any package | Format family, real Main entrants, Q sections, number of seeds, explicit group topology/crossing where applicable | Category-specific field geometry from label alone |
| EntryPolicy | Any compatible format/category | Explicit quota semantics, eligibility, cutoffs, seed authority, WC/alternates/replacement conditions | Missing reserved places, a Q winner, real entrant identity, a protected ranking counted as an extra seat |
| AwardPolicy | Ranked or unranked tournament | Main/qualification/group point stages; additive rules, BYE/WO gates; policy clock and validity | Points guessed from ATP category or tennis score; points in unranked events |
| SchedulePlan | Calendar-bound edition | Explicit Q/Main phase windows and round slots; season/week mapping, publication keys | Day/week from nominal category, cross-week overlap merely because source windows overlap |
| EditionBinding | Exactly one dated occurrence | Source/rights evidence + applied rule versions, actual overrides, approval of exact proposal, immutable snapshot | Retrospective mutation after template update, auto-approval of similar editions |
| Run state | Already-established domain lifecycle | Entry, Draw, actual slot execution, owned results/rankings, persisted provenance | A parallel JavaScript authority or fabricated Save state |

Template ID + revision is immutable in the proposed catalogue. Use the existing version resolution and explicit edition override approach in the previous companion. Do not copy policy contents or source evidence into a public combined dataset. A per-edition proposal can reference shared version IDs and record only actual deviations; Radim still approves each exact proposal. Changing geometry, policy or evidence invalidates the earlier proposal token; count an edition as approved/playable only through established contracts. The prototype below deliberately does **not** implement storage, version selection, token hashing or a general merge algorithm (previous fixture covers the small temporal-binding case).

## 2. Concrete existing interface mapping and limits

Static source inspection only, not a new Python test run. Paths below refer to the pinned buuk.

| Concern | Existing shared contract | Reusable today (shape only) | Remaining boundary |
|---|---|---|---|
| Main count vs physical capacity | `domain/tournaments/entry_field.py` / `TournamentEntryFieldCapacity.for_main_entrant_count` | 2..128 real entrants, power-of-two physical slots; explicit BYE/Q/WC counts. `direct_main_slots = main_draw_size - qualifiers - wild_cards - bye_slots` | Seat partitions beyond represented buckets need reviewed admission mapping, not widening direct count silently |
| Shared Q geometry | `domain/tournaments/fax_reference_bracket_topology.py` / `build_knockout_bracket_parts` | Equal Q sections, each with its own pending Q1..Qn winner, section capacity can exceed entrants | Helper requires positive Q spots and >=2 entrants per section, exact equal section sizes. Unequal sections and no-Q path cannot be coerced into this helper. The generic Entry capacity itself permits zero Q. |
| ATP source adapter | `domain/tournaments/atp_knockout_profile.py` / `ATPKnockoutProfile` | Generic shape plus explicit seed count, WC, Main/Q point stages, BO5 squash | Source/identity hashes, verified Q dates, admin-selected entrant policy; Q entrants capped at 128; source profile is not runtime ready. No zero-Q ATP profile in this schema. |
| Canonical Draw | `domain/tournaments/draw_authority.py`, `canonical_knockout_topology.py`; adapter `application/canonical_tournament_topology.py` | Engine owns player assignment, feeder IDs, BYEs and promotion | Do not generate canonical Draw nodes, RNG or player IDs from a statistical template; use the existing resolver |
| Groups and hybrid | `domain/tournaments/format_authority.py` / `TournamentGroupFormatConfiguration`, `TournamentFormatAuthority` | Equal groups, explicit balanced seed placements, exact crossing bijection, hybrid advance count a power of two | Fixed participant capacity cannot reserve separate Q, WC or BYE buckets; complex selection or preliminary phase needs reviewed bridge. No automatic seeding/crossing invented. |
| Native group edition | `domain/tournaments/calendar_groups.py` / `NativeGroupConfiguration`; `atp_sporting_profile.py` | Uses season-effective group rules, squash points/tie/W-O, group and KO BO | Full group configuration needs real Run/Branch owning rules and policy fingerprint, explicit point policy and announcement. ATP group profile is constrained to hybrid; source import requires one complete source week. |
| Round schedule | `domain/tournaments/knockout_run_schedule.py` / `KnockoutRunSchedule.validate_capacities`; `application/atp_knockout_schedule_preview.py` | Exact chronological Q then Main, one entry per physical round; common Q depth, same season, checked source weeks | Preview supports cross-week plans; no silent overlap or arbitrary S0/S1 transition. Exact Run calendar/source window/owner checks still required. |
| ATP sourced edition adoption | `application/atp_sourced_edition.py` / `preview_atp_sourced_edition`; `domain/tournaments/calendar_tour.py` / `CalendarEditionAuthority.validate_sources` | Actual source profile validation and group preview path | ATP knockout preview explicitly rejects execution pending native W52 Ranked integration (and/or Q dates); canonical native v4 adoption specifically rejects multi-week source. Not a blanket statement about every other implementation path. Codex owns native readiness. |
| Ranking | `application/canonical_tournament_points.py` and `native_canonical_ranked_awards.py` | Ownership and additive Q/Main award mechanisms already exist | Use exact approved award policy; source and publication week, expiry/ranking rule and resulting points need real acceptance. This fixture has no point values. |

The reusable surface is therefore smaller than the historical workload. Near-term pilot: ordinary Main/Q first, then larger multi-week geometry, then group/hybrid and category-specific admission. **A valid argument dictionary remains a shape, not an accepted Pydantic object, imported profile or playable event.**

## 3. Shape catalogue and measured arithmetic

Nine synthetic KO inputs and two group shapes, plus adversarial checks. The `physical_nodes` quantity counts all binary-tree nodes before BYE resolution; `nominal_contested_matches` excludes BYE advances, assuming no additional withdrawals/non-played outcomes and a fully resolved field. Both are different from actual played matches. This also clarifies the older companion's table labelled “Nominal nodes”: its numbers are the **nominal contested match count**, not physical nodes in non-power-of-two shapes.

| Main entrants | Main capacity | Q entrants / spots | Physical binary nodes | Nominal contested matches |
|---:|---:|---:|---:|---:|
| 28 | 32 | 16 / 4 | 43 | 39 |
| 32 | 32 | 16 / 4 | 43 | 43 |
| 32 | 32 | 24 / 6 | 49 | 49 |
| 48 | 64 | 16 / 4 | 75 | 59 |
| 56 | 64 | 28 / 7 | 84 | 76 |
| 96 | 128 | 32 / 16 | 143 | 111 |
| 96 | 128 | 48 / 12 | 163 | 131 |
| 128 | 128 | 128 / 16 | 239 | 239 |
| 32 | 32 | 12 / 4 (Q sections each 3) | 43 | 39 |

Two synthetic groups of four: 12 round-robin pairings; top two per group with explicitly supplied crossing -> additional 3 KO nodes; pure group -> zero KO nodes. Both formats use identical field size. Do not infer the real sporting policies of any package from this table.

| Adapter case | Expected behavior, proved in fixture |
|---|---|
| Quotas exact (DA/WC/Q/other reserved) | Conserves true field size; seeds and BYEs do not occupy additional entrant places |
| Residual reserved quota (e.g. special exemption) | Block projection until explicit policy maps the seat; do not make a direct entrant automatically |
| Missing quota, crossing, Q field | Draft with named missing prerequisite; no default. An independent schedule shape can still be reviewed while quota is deferred. |
| No Q explicitly | Generic Entry capacity shape is available; ATP sourced KO/FAX ATP helper is blocked |
| Unequal Q sizes with equal depth | Generic Entry capacity remains available; equal-section source helper blocked |
| Unequal Q depth | Additionally block shared round schedule shape |
| Group field with Q or WC reservation | Block fixed-field admission projection, not group arithmetic or source evidence |
| Unknown/custom phase chain | Explicitly blocked; cannot replace with a knockout or generic two-group flow |
| Cross-week plan | Chronology shape can be valid; native v4 same-week flag false. Not proof that actual source windows or global slot schedule fit. |
| Incomplete/non-existent round plan | Draft or error as applicable; no calendar/round slots filled automatically. |

`SHAPE_ONLY` means a structural mapping is available for that route, never an actual validated object. `DRAFT` means known identity/family exists but a required field is unset. `BLOCKED` means the selected adapter cannot express the requested feature with this mapping. `SHAPE_PROJECTED_WITH_ADAPTER_BLOCKERS` preserves valid partial results for other routes; `PROJECTION_BLOCKED` has no complete entry capacity. Unknown format family/identity remains handled at the preceding binding/identity gate, except the explicit `other` marker. The inner fixture checks exactly named prerequisites, not arbitrary fields or all possible data-schema mistakes. A missing group rules fingerprint is not filled even for complete group geometry. No output is production-ready.

## 4. Integration handoff by scenario (no execution yet)

Existing tests identified by reading, not executed or credited against current Gen II. Move/extend their *contracts* to native lifecycle after agreed interface; do not copy all fixtures or broaden CI.

| Wave | Representative synthetic shape(s) | Reuse existing tests / what to add | Exit criterion |
|---|---|---|---|
| P1 ordinary KO/Q, priority ATP 250/500 | 28/16/4; 32/16/4; 32/24/6; Q sections of 3 | `tests/application/test_arbitrary_main_draw_execution.py::test_thirteen_player_canonical_main_draw_closes_with_three_byes`; `test_canonical_tournament_topology.py::test_master_style_four_q_sections_feed_distinct_main_placeholders`; `test_authoritative_qualification_flow.py::test_production_qualification_bye_promotes_into_main_draw_and_closes_once` | One approved source-independent synthetic native event with each essential feature, one actual Q+Main result, explicit slot ownership, ranking/Save/reopen/replay; no generated source approval |
| P2 larger and multi-week, priority Masters/Slams | 48/64 bracket, 56/64, 96/128, 128; single/multiple Q rounds | Existing `KnockoutRunSchedule` + preview; `test_canonical_bye_is_removed_from_execution_and_freezes_known_winner`; `test_additive_qualification_points.py::test_qualifier_and_lucky_loser_receive_additive_q_plus_main_components` and BYE reward gate | Confirm distinct Q winners, physical round slots, no premature Main/award promotion, exact W52 source projection, Save/restart in middle and actual native multi-week completion. Address same-week adoption blocker upstream, not here. |
| P3 groups/finals | 2x4 with top2 crossover; pure groups | `tests/domain/test_tournament_format_topology_authority.py::test_group_configuration_requires_explicit_balanced_seed_slots`, `test_hybrid_crossing_uses_every_advancing_group_position_exactly_once`; `test_tournament_hybrid_knockout_bracket_authority.py::test_hybrid_bracket_replay_is_deterministic_and_does_not_consult_ranking_identity` | Actual group results/standings and hybrid progression, owned rules and awards, tie/WO/withdrawal handling; ranked/unranked cases. Finals Race/age/alternates not implemented by template topology. |
| P4 exceptions and reservations | No-Q, unequal Q, mixed phase chain, extra reserved places | Existing Entry resolver, `tests/domain/test_tournament_entry_field.py` partition/replacement; new bounded contract only when approved needed | Map or intentionally reject each sourced exception; no silent flattening. MDE→groups→KO, unequal groups, unrepresented qualifiers, historical entry rules remain individual reviewed adapters/policies if really required. |
| P5 bind 2024/25, then remaining 25 years | Existing 127 research keys; 23 sporting profiles already installed per prior census | Join existing rights-reviewed evidence/edition approval to specific immutable versions via prior crosswalk; category/year policy clocks separately | Compare resolved structures and awards against each approved proposal, no production Draft marked as complete; first 2-season checkpoint plus S3 W1 before full 27-season acceptance. Do not rerun huge historical simulations in this PR. |

Reuse for FAX (current reference shape and further category versions), PSA (same KO/qualification variants where approved), FIFA-inspired squash (group and hybrid where its actual rules fit). Each keeps an independent package binding, ranking scheme and data/rights gate. FIFA team-specific, national eligibility/tournament pathways and PSA ranking/category/qualifying specifics are **not** made valid merely by shared geometry. Their existing preparedness remains unchanged. Prior matrix still owns all four packages' release acceptance.

The owner need not select a new program for each historical edition. The next cut after native interface availability is a **single shared conversion adapter and narrow synthetic Pytest vector suite**, beginning with P1/P2. No branch or runtime claim until the responsible owner/coordination assignment allows it. Collect source facts and approvals only in the authorised workflow; no new extraction here.

## 5. Executed independent reference listing

Exactly 53/53 named checks passed, including a bounded grid over 2..128 Main entrants, 1..min(Main,16) equal Q sections, section sizes 2..8: 13,489 valid arithmetic combinations. The grid exercises seat/node conservation and BYE distinction, not players, actual draws, scheduling runtime, Pydantic or simulations. Individual negative vectors fail closed; repeat evaluation leaves input unchanged. The listing can be copied into a contemporary Node/JS host as a function body: `const result = new Function(listing)();`; require all checks pass and exact grid count. No network or third-party dependency.

```javascript
// Independent data-only contract fixture. No match/entry/ranking execution.
const assert = (ok, message) => { if (!ok) throw Error(message); };
const integer = (n, lo, hi, name) => {
  assert(Number.isInteger(n) && n >= lo && n <= hi, name);
  return n;
};
const power = n => Number.isInteger(n) && n >= 2 && (n & (n-1)) === 0;
const cap = n => 2 ** Math.ceil(Math.log2(integer(n, 2, 128, "entrants")));
const copy = x => JSON.parse(JSON.stringify(x));
const missing = x => x === null || x === undefined;
const names = ["direct", "wild_cards", "qualifiers", "reserved_other"];
// Input is a complete or partial synthetic format definition, not an edition.
function project(def) {
  const d = copy(def), needs = [], blockers = [];
  assert(typeof d.id === "string" && d.id.startsWith("synthetic:"), "test-only");
  assert(Number.isInteger(d.revision) && d.revision > 0, "revision");
  assert(["knockout", "groups", "groups_knockout", "other"].includes(d.family), "family");
  const result = {id:d.id, revision:d.revision, geometry:null, capacity:null,
    groupFields:null, rounds:null, needs, blockers, production_ready:false};
  const need = (...keys) => keys.filter(k => missing(d[k])).forEach(k => needs.push(k));
  const finish = () => {
    const route = (applies, relevant) => !applies ? "NOT_APPLICABLE" :
      needs.length ? "DRAFT" : relevant.some(x=>blockers.includes(x)) ?
      "BLOCKED" : "SHAPE_ONLY";
    const k = d.family === "knockout", g = ["groups","groups_knockout"].includes(d.family);
    const reserved = "RESERVED_SEAT_POLICY_NOT_MAPPED",
      unequal = "SHARED_FAX_ATP_GEOMETRY_REQUIRES_EQUAL_SECTIONS",
      noQ = "ATP_SOURCED_KO_REQUIRES_Q", fixed = "FIXED_GROUP_FIELD_ADMISSION_NOT_MAPPED";
    return {...result, routes:{
      entry_capacity:route(k||g,[reserved,fixed]),
      shared_fax_atp_q_geometry:route(k,[reserved,unequal,noQ]),
      atp_knockout_profile_shape:route(k,[reserved,unequal,noQ,"ATP_PROFILE_Q_LIMIT"]),
      round_schedule_shape:route(k,["SHARED_ROUND_SCHEDULE_REQUIRES_EQUAL_DEPTH"]),
      native_group_shape:route(g,[reserved,fixed])
    }, state: needs.length ? "DRAFT" : !result.capacity ? "PROJECTION_BLOCKED" :
      blockers.length ? "SHAPE_PROJECTED_WITH_ADAPTER_BLOCKERS" : "SHAPE_PROJECTED"};
  };
  if (d.family === "other") {
    blockers.push("CUSTOM_PHASE_CHAIN_NOT_REPRESENTED");
    return finish();
  }
  need("main_entrants", "qualification_sections", "seeds");
  if (needs.length) return finish();
  const n = integer(d.main_entrants, 2, 128, "main_entrants");
  assert(Array.isArray(d.qualification_sections), "sections");
  const sections = d.qualification_sections.map(x => integer(x, 2, 128, "q section"));
  const q = sections.reduce((a,b)=>a+b,0), spots = sections.length;
  assert(spots <= n, "Q placeholders exceed Main");
  integer(d.seeds, 0, n, "seeds");
  // Only from explicit slot partitions, not the category label.
  if (missing(d.quota)) needs.push("quota");
  else {
    assert(typeof d.quota === "object" && !Array.isArray(d.quota), "quota");
    assert(Object.keys(d.quota).every(k => names.includes(k)), "unknown seat bucket");
    for (const k of names) {
      if (missing(d.quota[k])) needs.push("quota."+k);
      else integer(d.quota[k], 0, n, "quota."+k);
    }
    if (!needs.length) {
      assert(names.reduce((s,k)=>s+d.quota[k],0) === n, "seat conservation");
      assert(d.quota.qualifiers === spots, "qualifier count");
      if (d.quota.reserved_other !== 0) blockers.push("RESERVED_SEAT_POLICY_NOT_MAPPED");
    }
  }
  if (d.family === "knockout") {
    const m = cap(n), qc = sections.map(cap);
    result.geometry = {
      main_capacity:m, main_byes:m-n, qualification_entrants:q,
      sections:sections.map((entrants,i)=>({
        placeholder:"Q"+(i+1), entrants, capacity:qc[i], byes:qc[i]-entrants
      })),
      physical_nodes:m-1+qc.reduce((s,c)=>s+c-1,0),
      nominal_contested_matches:n-1+q-spots
    };
    result.rounds = {main:Math.log2(m), qualification:qc.length ? Math.max(...qc.map(Math.log2)) : 0};
    if (q > 128) blockers.push("ATP_PROFILE_Q_LIMIT");
    if (spots === 0) blockers.push("ATP_SOURCED_KO_REQUIRES_Q");
    if (new Set(sections).size > 1) blockers.push("SHARED_FAX_ATP_GEOMETRY_REQUIRES_EQUAL_SECTIONS");
    if (new Set(qc).size > 1) blockers.push("SHARED_ROUND_SCHEDULE_REQUIRES_EQUAL_DEPTH");
    if (!needs.length && d.quota.reserved_other === 0) {
      result.capacity = {
        main_draw_size:m, qualification_draw_size:q, qualifier_spots:spots,
        wild_card_slots:d.quota.wild_cards, bye_slots:m-n
      };
      assert(m-spots-d.quota.wild_cards-(m-n) === d.quota.direct, "direct projection");
    }
    return finish();
  }
  // Existing fixed participant/group authority cannot represent separate Q/WC seats.
  if (spots || (!needs.length && d.quota.wild_cards)) blockers.push("FIXED_GROUP_FIELD_ADMISSION_NOT_MAPPED");
  need("group_count", "group_size", "seeded_slots_per_group", "seed_placements",
       "advancing_per_group", "crossings", "group_best_of");
  if (needs.length) return finish();
  const g = integer(d.group_count, 1, 64, "group_count");
  const s = integer(d.group_size, 2, 128, "group_size");
  assert(g*s === n, "group field capacity");
  const per = integer(d.seeded_slots_per_group, 0, s, "seeded_slots_per_group"),
    a = integer(d.advancing_per_group, 0, s, "advancing_per_group");
  assert([3,5].includes(d.group_best_of), "group best of");
  assert(Array.isArray(d.seed_placements) && d.seed_placements.length === g*per &&
    d.seeds === g*per, "seed placement count");
  const seedNums = new Set(), seedSlots = new Set(), groupSeedCounts = Array(g).fill(0);
  for (const p of d.seed_placements) {
    integer(p.seed_number, 1, d.seeds, "seed_number");
    integer(p.group_index, 1, g, "seed group");
    integer(p.slot_index, 1, s, "seed slot");
    seedNums.add(p.seed_number); seedSlots.add(p.group_index+":"+p.slot_index);
    groupSeedCounts[p.group_index-1]++;
  }
  assert(seedNums.size === d.seeds && seedSlots.size === d.seeds &&
    groupSeedCounts.every(x=>x === per), "seed bijection");
  assert(Array.isArray(d.crossings), "crossings");
  const advances = g*a;
  if (d.family === "groups") assert(a===0 && d.crossings.length===0, "groups only");
  else {
    assert(a>0 && power(advances), "hybrid advance capacity");
    assert(d.crossings.length === advances/2, "crossing count");
    const indexes = new Set(), sources = new Set();
    for (const p of d.crossings) {
      indexes.add(integer(p.match_index,1,advances/2,"match_index"));
      for (const item of [p.top,p.bottom]) {
        integer(item.group_index,1,g,"crossing group");
        integer(item.finishing_position,1,a,"crossing position");
        sources.add(item.group_index+":"+item.finishing_position);
      }
    }
    assert(indexes.size===advances/2 && sources.size===advances,"crossing bijection");
  }
  result.geometry = {group_matches:g*s*(s-1)/2,
    knockout_nodes:a ? advances-1 : 0};
  result.geometry.nominal_contested_matches = result.geometry.group_matches + result.geometry.knockout_nodes;
  // Partial argument dictionary only: never fabricate effective group-rule fingerprint.
  result.groupFields = {
    group_count:g, group_size:s, seeded_slots_per_group:per,
    group_seed_placements:d.seed_placements, match_best_of:d.group_best_of,
    advancing_per_group:a, knockout_crossings:d.crossings
  };
  if (blockers.length === 0) result.capacity = {geometry_kind:"fixed_participant_field",
    main_draw_size:n, qualification_draw_size:0, qualifier_spots:0,
    wild_card_slots:0, bye_slots:0};
  return finish();
}
// Check the frozen explicit round schedule contract, not day-level scheduling.
// A cross-week plan can be valid for preview while native v4 adoption is blocked.
function schedule(p, plan) {
  assert(p.geometry && p.rounds, "knockout projection required");
  if (missing(plan)) return {state:"DRAFT", needs:["round_schedule"]};
  assert(Number.isInteger(plan.weeks_per_year) && plan.weeks_per_year > 0,"calendar W");
  assert(Array.isArray(plan.qualification) && Array.isArray(plan.main), "schedule arrays");
  assert(plan.qualification.length===p.rounds.qualification &&
    plan.main.length===p.rounds.main,"physical round coverage");
  assert(!p.blockers.includes("SHARED_ROUND_SCHEDULE_REQUIRES_EQUAL_DEPTH"),"unequal Q depth");
  const r = [...plan.qualification,...plan.main];
  let prev = null;
  for (const x of r) {
    integer(x.season,0,49,"season");
    integer(x.week,1,plan.weeks_per_year,"week");
    integer(x.slot,1,Number.MAX_SAFE_INTEGER,"slot");
    assert(x.season === r[0].season,"same season");
    const k = [x.week,x.slot];
    assert(!prev || k[0]>prev[0] || (k[0]===prev[0] && k[1]>prev[1]),"chronology");
    prev = k;
  }
  return {state:"SCHEDULE_SHAPE_VALID", cross_week:new Set(r.map(x=>x.week)).size>1,
    native_v4_same_week:new Set(r.map(x=>x.week)).size===1,
    production_ready:false};
}
// All inputs are synthetic shape vectors; the name is not a historical event.
const ko = (n, sections, wild=0, reserved=0) => ({
  id:"synthetic:ko-"+n+"-"+sections.join("-"),revision:1,family:"knockout",
  main_entrants:n, qualification_sections:sections, seeds:0, quota:{
    direct:n-sections.length-wild-reserved,wild_cards:wild,qualifiers:sections.length,
    reserved_other:reserved
  }
});
const group = () => ({
  id:"synthetic:group-eight",revision:1,family:"groups_knockout",
  main_entrants:8, qualification_sections:[], seeds:2,
  quota:{direct:8,wild_cards:0,qualifiers:0,reserved_other:0},
  group_count:2,group_size:4,seeded_slots_per_group:1,
  seed_placements:[{seed_number:1,group_index:1,slot_index:1},
    {seed_number:2,group_index:2,slot_index:1}],
  advancing_per_group:2,group_best_of:5,
  crossings:[{match_index:1,top:{group_index:1,finishing_position:1},
    bottom:{group_index:2,finishing_position:2}},
    {match_index:2,top:{group_index:2,finishing_position:1},
    bottom:{group_index:1,finishing_position:2}}]
});
const rpt = [];
function check(name, run) {
  try { assert(run() === true, "false"); rpt.push({name,pass:true}); }
  catch(e) { rpt.push({name,pass:false,error:String(e)}); }
}
function reject(name, run, wanted) {
  check(name,()=>{try{run();return false;}catch(e){return e.message===wanted;}});
}
function change(obj,fn){const x=copy(obj);fn(x);return x;}
for (const [n,q,spots,w,physical,played] of [
  [28,16,4,3,43,39],[32,16,4,3,43,43],[32,24,6,2,49,49],
  [48,16,4,4,75,59],[56,28,7,5,84,76],
  [96,32,16,8,143,111],[96,48,12,8,163,131],[128,128,16,8,239,239],
  [32,12,4,3,43,39]
]) {
  const d=ko(n,Array(spots).fill(q/spots),w), p=project(d);
  check("KO "+n+"/"+q+"/"+spots,()=>p.state==="SHAPE_PROJECTED" &&
    p.geometry.physical_nodes===physical && p.geometry.nominal_contested_matches===played &&
    p.capacity.main_draw_size===cap(n) && p.capacity.bye_slots===cap(n)-n &&
    p.geometry.sections.every((s,i)=>s.placeholder==="Q"+(i+1)) &&
    p.production_ready===false);
}
const e=ko(28,[4,4,4,4],3), p=project(e);
check("direct excludes Q WC BYE",()=>p.capacity.main_draw_size-p.capacity.qualifier_spots-
  p.capacity.wild_card_slots-p.capacity.bye_slots===21);
check("missing Q distinct from explicit none",()=>project(change(e,x=>delete x.qualification_sections)).state==="DRAFT" &&
  project(ko(32,[])).blockers.includes("ATP_SOURCED_KO_REQUIRES_Q"));
check("generic no-Q capacity vs ATP adapter",()=>{const t=project(ko(32,[]));return t.routes.entry_capacity==="SHAPE_ONLY" && t.routes.atp_knockout_profile_shape==="BLOCKED" && t.state==="SHAPE_PROJECTED_WITH_ADAPTER_BLOCKERS";});
check("missing quota",()=>project(change(e,x=>delete x.quota)).needs.includes("quota"));
check("deferred reserved quota",()=>project(change(e,x=>x.quota.reserved_other=null)).state==="DRAFT");
check("reserved not silently direct",()=>project(ko(32,[4,4],3,1)).capacity===null);
reject("unknown seat bucket",()=>project(change(e,x=>x.quota.protected_rank=2)),"unknown seat bucket");
reject("overbook",()=>project(change(e,x=>x.quota.direct++)),"seat conservation");
reject("underbook",()=>project(change(e,x=>x.quota.direct--)),"seat conservation");
reject("mismapped Q",()=>project(change(e,x=>{x.quota.qualifiers--;x.quota.direct++;})),"qualifier count");
reject("seeds exceed true entrants",()=>project(change(e,x=>x.seeds=29)),"seeds");
reject("fraction entrant",()=>project(change(e,x=>x.main_entrants=28.5)),"main_entrants");
reject("too large main",()=>project(ko(129,[4,4])),"main_entrants");
reject("too many Q links even in Draft",()=>project(change(ko(2,[2,2]),x=>{x.quota=null;x.qualification_sections=[2,2,2];})),"Q placeholders exceed Main");
reject("one-person Q section",()=>project(ko(32,[1,4])),"q section");
check("unequal Q same depth",()=>project(ko(32,[3,4])).blockers.join(",")==="SHARED_FAX_ATP_GEOMETRY_REQUIRES_EQUAL_SECTIONS");
check("unequal Q stays separate from entry capacity",()=>{const t=project(ko(32,[3,4]));return t.routes.entry_capacity==="SHAPE_ONLY" && t.routes.shared_fax_atp_q_geometry==="BLOCKED";});
check("unequal Q depth",()=>project(ko(32,[2,4])).blockers.includes("SHARED_ROUND_SCHEDULE_REQUIRES_EQUAL_DEPTH"));
check("Q >128 adapter limit",()=>project(ko(32,[128,128])).blockers.includes("ATP_PROFILE_Q_LIMIT"));
check("groups+KO 15",()=>{const t=project(group());return t.state==="SHAPE_PROJECTED" &&
  t.geometry.nominal_contested_matches===15 && t.capacity.main_draw_size===8 &&
  !("group_rules_policy_fingerprint" in t.groupFields);});
check("groups only 12",()=>project(change(group(),x=>{
  x.family="groups";x.advancing_per_group=0;x.crossings=[];
})).geometry.nominal_contested_matches===12);
check("deferred crossing",()=>project(change(group(),x=>x.crossings=null)).state==="DRAFT");
reject("duplicate seed",()=>project(change(group(),x=>x.seed_placements[1].seed_number=1)),"seed bijection");
reject("duplicate seed slot",()=>project(change(group(),x=>x.seed_placements[1].group_index=1)),"seed bijection");
reject("duplicate crossing",()=>project(change(group(),x=>x.crossings[1].top=x.crossings[0].top)),"crossing bijection");
reject("non-advancing crossing",()=>project(change(group(),x=>x.crossings[1].top.finishing_position=3)),"crossing position");
reject("group capacity",()=>project(change(group(),x=>x.group_size=3)),"group field capacity");
reject("groups-only cannot retain knockout",()=>project(change(group(),x=>x.family="groups")),"groups only");
check("group WC requires mapping",()=>project(change(group(),x=>{x.quota.direct--;x.quota.wild_cards++;})).blockers.includes("FIXED_GROUP_FIELD_ADMISSION_NOT_MAPPED"));
check("group Q requires mapping",()=>project(change(group(),x=>{x.quota.direct--;x.quota.qualifiers++;x.qualification_sections=[4];})).routes.native_group_shape==="BLOCKED");
check("custom phase chain explicit block",()=>project(change(group(),x=>x.family="other")).state==="PROJECTION_BLOCKED");
reject("not synthetic",()=>project(change(e,x=>x.id="real")),"test-only");
const runPlan={weeks_per_year:52,
  qualification:[{season:0,week:5,slot:1},{season:0,week:5,slot:2}],
  main:[1,2,3,4,5].map(slot=>({season:0,week:6,slot}))};
check("cross-week plan valid preview shape",()=>{const r=schedule(p,runPlan);
  return r.state==="SCHEDULE_SHAPE_VALID" && r.cross_week && !r.native_v4_same_week;});
check("same-week projection",()=>schedule(p,change(runPlan,x=>{
  x.main=x.main.map((r,i)=>({...r,week:5,slot:i+3}));
})).native_v4_same_week);
check("schedule review independent of deferred quota",()=>schedule(project(change(e,x=>x.quota=null)),runPlan).state==="SCHEDULE_SHAPE_VALID");
check("schedule deferred",()=>schedule(p,null).state==="DRAFT");
reject("round omitted",()=>schedule(p,change(runPlan,x=>x.main.pop())),"physical round coverage");
reject("Q round omitted",()=>schedule(p,change(runPlan,x=>x.qualification.pop())),"physical round coverage");
reject("duplicate slot",()=>schedule(p,change(runPlan,x=>x.qualification[1].slot=1)),"chronology");
reject("main before Q",()=>schedule(p,change(runPlan,x=>x.main[0].week=4)),"chronology");
reject("cross season",()=>schedule(p,change(runPlan,x=>x.main[0].season=1)),"same season");
reject("W53 in W52",()=>schedule(p,change(runPlan,x=>x.main[0].week=53)),"week");
const before=JSON.stringify(e);
check("repeat equals",()=>JSON.stringify(project(e))===JSON.stringify(project(e)) &&
  JSON.stringify(e)===before);
// Exhaustive finite arithmetic grid, not a match simulation.
let grid=0;
check("bounded grid 2..128, equal sections 2..8",()=>{
  for(let n=2;n<=128;n++) for(let slots=1;slots<=Math.min(n,16);slots++)
    for(let k=2;k<=8;k++){
      const a=project(ko(n,Array(slots).fill(k)));
      if(a.state!=="SHAPE_PROJECTED" || a.geometry.nominal_contested_matches!==n-1+slots*(k-1) ||
        a.geometry.physical_nodes-a.geometry.nominal_contested_matches !==
          a.geometry.main_byes+a.geometry.sections.reduce((t,s)=>t+s.byes,0)) return false;
      grid++;
    }
  return true;
});
return {checks:rpt.length,pass:rpt.filter(x=>x.pass).length,grid,results:rpt};
```

## 6. Recorded named outcomes

- KO 28/16/4: PASS
- KO 32/16/4: PASS
- KO 32/24/6: PASS
- KO 48/16/4: PASS
- KO 56/28/7: PASS
- KO 96/32/16: PASS
- KO 96/48/12: PASS
- KO 128/128/16: PASS
- KO 32/12/4: PASS
- direct excludes Q WC BYE: PASS
- missing Q distinct from explicit none: PASS
- generic no-Q capacity vs ATP adapter: PASS
- missing quota: PASS
- deferred reserved quota: PASS
- reserved not silently direct: PASS
- unknown seat bucket: PASS
- overbook: PASS
- underbook: PASS
- mismapped Q: PASS
- seeds exceed true entrants: PASS
- fraction entrant: PASS
- too large main: PASS
- too many Q links even in Draft: PASS
- one-person Q section: PASS
- unequal Q same depth: PASS
- unequal Q stays separate from entry capacity: PASS
- unequal Q depth: PASS
- Q >128 adapter limit: PASS
- groups+KO 15: PASS
- groups only 12: PASS
- deferred crossing: PASS
- duplicate seed: PASS
- duplicate seed slot: PASS
- duplicate crossing: PASS
- non-advancing crossing: PASS
- group capacity: PASS
- groups-only cannot retain knockout: PASS
- group WC requires mapping: PASS
- group Q requires mapping: PASS
- custom phase chain explicit block: PASS
- not synthetic: PASS
- cross-week plan valid preview shape: PASS
- same-week projection: PASS
- schedule review independent of deferred quota: PASS
- schedule deferred: PASS
- round omitted: PASS
- Q round omitted: PASS
- duplicate slot: PASS
- main before Q: PASS
- cross season: PASS
- W53 in W52: PASS
- repeat equals: PASS
- bounded grid 2..128, equal sections 2..8: PASS

**Limitations / next verification:** The local executor failed startup; these are connector-side V8 checks only. The shape projection is independent of Python's strict schemas; effective rule owners/fingerprints, actual player selection, actual canonical Draw creation, exact source-date mapping, point policies, schedule conflicts between tournaments, global slot/lifecycle orchestration, real Draft Save/notification, approvals and rights are not tested. No application or live match tests were run. Existing source references remain at their prior commits; no repeat of the research audit. The exact PR head must be checked separately. Rollback: discard this standalone Markdown addition (no shared state, production data or core changed).
