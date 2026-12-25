# Universal point-award policy contract — synthetic review, 2026-12-17

Scope: #2243 / #2258, ATP 2000–2026 mandatory in the first pre-alpha; FAX first regression reference; FIFA/PSA protected as separate consumers. Pinned integration tree `fa4cd02dc5227768f75b3d12d3501a40ded30a68`; previous format/KO probes in this directory. No source acquisition, source-rights clearance, edition approval, production adapter, native career, actual match simulation, CI configuration, or shared engine change. IP-02 remains BLOCKED for public source publication. No merge.

## 1. Separate sport policy from execution, season and edition

An edition binds independently versioned format, entry, scoring, award and ranking policies; each is selected by explicit identity/scope/effective dates and source approval, never by a guessed category name. Keep the existing binding contract. This layer only handles point award shapes.

| Layer | Content that must be explicit | Binding rule |
|---|---|---|
| Award template | Ranked/unranked; cumulative Main reached-stage values, physical Q round loss values + qualifier, played group win award, formula/bonus policy and applicability | Same exact rules across editions may share one immutable revision; preserve raw physical Q labels even if normalized values coincide. |
| Ranking policy | Validity basis (Run W or explicit fixed interval), counted events/Best N, mandatory categories, exemptions, freezes, race semantics, ranking scope | Separately versioned; no inference from the points table or calendar year alone. |
| Format | Actual physical brackets, group sizes/advancers, phase and entry status | Validate exact award stage coverage against resolved shape; a 28-player draw padded to 32 still needs the physical round-of-32 form. |
| Edition | Stable edition identity, resolved references, source-specific evidence, individual exceptions and Radim's approval | Bind immutable revisions + digests; a historical correction creates a new revision and explicit approval, never changes already-bound results. |
| Run / execution | Run calendar W, completed week, publication week, branch, authorized result/award/ranking owners | No new history ledger; result owner authenticates accepted records; publication is a separate step. |

Template hash excludes the runtime W and route, resolved binding captures both and effective validity. Synthetic probe hash is only a comparison, not a production authority or an approval. Production key must include the complete effective-dated source and authorization binding from the previous contract. Never treat a seeded fixture, compatible adapter, matched shape or successful probe as an approved edition.

**Draft/Set later:** unresolved required slots and missing source/approval remain explicit; authored zero is valid and different from absent/null. Allow storing partial objects and scoped reminders; block only the dependent operation (e.g. award authority or transition requiring it), not unrelated career work. No silent defaults, nearby-era fallback, coercion of booleans/fractions, stage dropping, or retrospective rebinding. Unranked explicitly has no table, Q/Main/group points or ranking validity. Do not equate an incomplete ranked Draft with unranked.

## 2. Current reusable engine evidence

| Capability | Exact source boundary on pinned integration tree | Status/limitation |
|---|---|---|
| Strict authored point stage keys/nonnegative integer | `domain/rankings/points.py` | Alias normalization exists; new templates use canonical names; exact coverage validation before Pydantic coercion is needed. |
| Q round translation | `application/scheduled_knockout_results.py::scheduled_point_distribution` | Requires positive equal physical Q sections from source profile; maps from final back to Q-final, Q-semi, Q-round; two deeper rounds with different points **reject**. Equal values can collapse without amount change but retain source labels. |
| Q plus Main including lucky loser | `application/canonical_tournament_points.py::build_knockout_player_point_awards` | Existing clock-free owner composes two components from actual phase history, rejects contradictory counters; BYE alone does not unlock higher points, W/O advancing exception is distinct from a played win. A retirement scored as a played match uses existing classification; do not assume historical rules always agree. |
| Ranked group and hybrid | `domain/tournaments/calendar_groups.py`, `hybrid_ranking_policy_authority.py::hybrid_phase_point_components` | Played group wins + final KO component once. Ranked group W/O rewards >0 are rejected by native closure. Group-only multiple groups must not invent an overall champion; legacy single-group semantics are different. |
| Unranked group/hybrid | `domain/tournaments/calendar_tour.py`, group closure | Explicit no awards; existing unranked Next Gen tests. Never use as fallback for missing ranked data. |
| Ranking candidate | `domain/rankings/calendar_official.py::calculate_calendar_official_ranking` | Run-clock-aware Best N, explicit validity, next-week eligibility, expiry, no future leakage or duplicate Edition/player; pure candidate only. Scheduled ATP result adapter has W-based validity and requires a following publication week. Separate existing native v4 adoption constraints. |
| Canonical native ranking close | `application/native_canonical_ranked_awards.py` and #1894 | Existing route includes same-week/legacy W61 behavior; do not infer entire Gen II has that limit. #1894 scheduled knockout adoption is open, not proof of Gen II path. |
| Legacy stage naming | `domain/tournaments/calendar_tour.py` | Older route uses e.g. round16; shared points use round_of_16. Route-specific explicit translation required, not blind conversion. |
| Ranking versus Race | Canonical award sets both to same amount | Does NOT certify historical ATP Race policy, mandatory counted categories, opponent-ranking bonuses or special validity regimes. |

All source paths above are under `src/beta_engine/`. No independent match, ranking or persistence implementation proposed here.

### Evidence actually retrieved (not new tests)

[#1763](https://github.com/Jasmetk0/squash-tour-beta/pull/1763), merged at `948d730610df1b3985ece737be5e3c33403097b5`:

- [Actual job log 43060996613 / 130663325585](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43060996613/job/130663325585), tested merge `dca63d4`: 105 passed, 5801 deselected, 1 warning, 676.72 s; additional 24 passed (0.04 s). Includes 15-match ATP Finals, unranked Next Gen, additive 44-player qualification/Main test, terminal horizon and modern W80 clock test. Not current Gen II native ATP acceptance.
- [Actual job log 43061701404 / 130665703260](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43061701404/job/130665703260): 13 passed in 2203.08 s for native W52 group HTTP/SQLite, cross-week, restart and withdrawal tests. Do not repeat this expensive suite merely to certify a Markdown document.
- Compare exact blobs of previous base `04c9879c49921865e35240cbcf411426d84ef68d` to pinned current tree; 6 of 8 sampled files unchanged. Two changed files are not identical; the point-distribution function itself was also checked for equality. This supports reuse, not a fresh runtime pass.

| File (paths relative to repo) | Prior blob | Current blob |
|---|---|---|
| `src/beta_engine/application/scheduled_knockout_results.py` | `249089fc667b` | `8493b6361666` (changed) |
| `src/beta_engine/application/canonical_tournament_points.py` | `cd271c92940c` | `cd271c92940c` (same) |
| `src/beta_engine/domain/rankings/points.py` | `3311278b8b47` | `3311278b8b47` (same) |
| `src/beta_engine/domain/rankings/calendar_official.py` | `7d938f4a8d7b` | `8032358559af` (changed) |
| `src/beta_engine/domain/tournaments/hybrid_ranking_policy_authority.py` | `d2f84e7652d7` | `d2f84e7652d7` (same) |
| `src/beta_engine/domain/tournaments/calendar_groups.py` | `798add75db2b` | `798add75db2b` (same) |
| `tests/application/test_scheduled_knockout_results.py` | `1133a36f1e38` | `1133a36f1e38` (same) |
| `tests/api/test_atp_next_gen_edition.py` | `fc5fa18e6387` | `fc5fa18e6387` (same) |

Existing tests already cover deep unequal Q collision, 44-player Q + Main, no premature ranking, W52 expiration, W80 and terminal horizon; `tests/application/test_additive_qualification_points.py` covers QW/LL, BYE and authoritative point records. Use these as anchors when full runtime becomes available.

## 3. Historical ATP mapping (no new real tables)

This is a workqueue against existing research, not a new ATP fact claim. Reuse approval/provenance from source bundles (prior consolidation review). Do not reconstruct points from modern tables or turn a missing rule into a synthetic zero. Each row remains Draft unless independently approved and rights-cleared.

| Research queue | Existing material | Needed exact historical policy units |
|---|---|---|
| 2024–2025 first technological gate | edition/series/shape crosswalk, previous binding/projection fixtures, existing modern scheduled and group tests | Link actual authorized table per category/format/date, Q loss amounts, W/O/BYE/retirement semantics, ranked vs unranked, rankings & Race; compare both years' qualification geometry and policy table exceptions. |
| 2000–2002 | #2028 existing source candidate | Resolve bonus-vs-fixed points rules and rating basis, cumulative rounds, qualifiers, annual ranking/Race distinction. |
| 2003–2012 | #2027 existing source candidate | Resolve effective transition dates, historical category IDs, changes in Q points, bonus/mandatory/counting exceptions; split by actual revisions rather than each edition. |
| 2013–2014 | gap in the identified ranking-rule shard coverage | Rights-cleared rules evidence and exact dates, not interpolate adjacent seasons. |
| 2015–2020 | #2030 existing source candidate | Confirm rules by period, exceptional 2020 calendar/ranking handling and explicit continuation policies; never simulate canceled edition. |
| 2021–2025 | consolidation gap in identified ranking-rule shard coverage (edition register evidence separately exists) | Identify approved revisions and transition/validity exceptions; prioritize 2024/25, then backfill. |
| 2026 | #2030 partial and future-status candidate kept separate | Validate completed/canceled/not-held/future statuses independently; no fictitious result or approval. |

Individual resolution: Finals and other group/hybrid rule variants; team/invitational/unranked formats; source editions with no Q or unsupported/unequal Q layout; distinct deeper Q awards; nonstandard bonus/eligibility/disciplinary counting; canceled/postponed/rescheduled dates; sources that disagree, missing fields, unknown status, or licensing constraints. Category-wide rules should never mask these exceptions. No counts of actual resolved/approved 2024/25 awards claimed in this stage. Existing #2027/#2028/#2030 are source review candidates, not merge instruction.

## 4. Synthetic policy probe

[universal_award_policy_probe.py](universal_award_policy_probe.py) contains 32 explicit synthetic vectors and real-function fixture calls. Accepts 10 shapes (ranked Main/Q, generic no-Q, two clocks, fixed validity, equal early Q values, group/hybrid, unranked hybrid); rejects 22 invalid drafts/unsupported inputs. Shape limits of 2..128 powers of two belong to this probe only, not a claim about all sport formats. No real tables, players, editions, or production approvals. IDs repeated between adversarial inputs are not published catalogue revisions. The probe checks only required fields represented by its small fixture schema; full source provenance, identity/effective dates, auth and operation readiness remain outside it.

Run **only** when an isolated checkout with dependencies exists:

```sh
PYTHONPATH=src python docs/coordination/packages/universal_award_policy_probe.py
```

Local executor provisioning failed. Python probe **NOT RUN**; no claims about Python/Pydantic, actual model construction, persistence or match execution. It imports the real stage normalizer, physical round mapping, scheduled Q mapper, canonical award composer, hybrid phase component helper and pure calendar candidate. Expected additional fixtures (pending): immutable copied rule identity under changed points and clock, group 3 wins + champion = 176; synthetic four-player awards 137/106/73/66; BYE/Q 94 vs W/O/Q 106; ranking at next week and expiry total 382 → 0. No simulated matches, just minimal synthetic match facts. These two BYE/W/O cases exercise the pure award helper, not actual bracket or result owner. Group helper does not establish W/O/result validity; true closure needs its own acceptance.

**Executed independent reference:** connector-side V8 (below), 10 accepted + 22 exact expected rejections + 3 binding assertions = **35/35 checks** before commit. Uses the JSON vectors embedded in Python file, not Python/engine. No external package or CI dispatch. Reference checks strict finite integer semantics; actual Python point validator used by pending probe. This is projection logic, not production authority.

```javascript
function compileAward(d) {
  function stop(s){throw Error(s)}
  const point=x=>Number.isSafeInteger(x)&&x>=0;
  const cap=x=>Number.isInteger(x)&&x>=2&&x<=128&&(x&(x-1))===0;
  for(const k of ["ranked","bonus","group_win"]) if(d[k]==null)stop("DRAFT:"+k);
  if(typeof d.ranked!=="boolean")stop("INVALID_RANK_STATUS");
  if(d.bonus!=="none")stop("BONUS_POLICY_REQUIRED");
  if(!point(d.group_win))stop("INVALID_POINT");
  if(!Number.isSafeInteger(d.weeks)||d.weeks<1)stop("INVALID_CLOCK");
  if(!["knockout","groups","groups_knockout"].includes(d.kind))stop("UNKNOWN_KIND");
  if((d.kind==="groups"?d.main_capacity!==0:!cap(d.main_capacity))|| (d.q_capacity!==0&&!cap(d.q_capacity)))stop("INVALID_CAPACITY");
  if(d.kind!=="knockout"&&(d.q_capacity!==0||Object.keys(d.qualification).length))stop("GROUP_Q_UNSUPPORTED");
  if(d.kind==="knockout"&&d.group_win!==0)stop("KNOCKOUT_GROUP_AWARDS");
  if(d.route==="scheduled_atp"&&(d.kind!=="knockout"||d.q_capacity===0))stop("SOURCED_Q_REQUIRED");
  if(!["scheduled_atp","generic","native_group"].includes(d.route))stop("UNKNOWN_ROUTE");
  if(d.route==="native_group"&&d.kind==="knockout")stop("UNKNOWN_ROUTE");
  if(!d.ranked){
    if(d.group_win!==0||Object.keys(d.main).length||Object.keys(d.qualification).length)stop("UNRANKED_AWARDS");
    if(d.validity_mode!=="not_applicable"||d.fixed_validity!==null)stop("INVALID_CLOCK");
    return {main_stage:null,q_stage_count:0,validity:null,table:{},production_ready:false};
  }
  if(d.route==="scheduled_atp"&&d.validity_mode!=="run_weeks")stop("SOURCED_VALIDITY_W");
  let validity;
  if(d.validity_mode==="run_weeks"&&d.fixed_validity===null)validity=d.weeks;
  else if(d.validity_mode==="fixed"&&Number.isSafeInteger(d.fixed_validity)&&d.fixed_validity>0)validity=d.fixed_validity;
  else stop("INVALID_CLOCK");
  const stages=["champion","finalist","semifinal","quarterfinal","round_of_16","round_of_32","round_of_64","round_of_128"];
  const m=d.main_capacity?stages.slice(0,1+Math.log2(d.main_capacity)):[];
  const n=Math.log2(d.q_capacity||1);
  const q=n?["qualifier",...Array.from({length:n},(_,i)=>"round_"+(n-i)+"_loss")]:[];
  function table(t,keys,prefix){
    if(Object.keys(t).some(k=>!keys.includes(k)))stop(prefix+"_STAGE_SET");
    if(keys.some(k=>!Object.hasOwn(t,k)))stop("MISSING_"+prefix+"_STAGES");
    for(const k of keys){
      if(t[k]==null)stop("DRAFT:"+(prefix==="MAIN"?"main.":"qualification.")+k);
      if(!point(t[k]))stop("INVALID_POINT");
    }
    if(keys.some((k,i)=>i>0&&t[k]>t[keys[i-1]]))stop("DESCENDING_"+prefix);
  }
  table(d.main,m,"MAIN");table(d.qualification,q,"Q");
  const out={...d.main};
  for(const k of q){
    const dist=k==="qualifier"?-1:n-Number(k.split("_")[1]);
    const key=dist===-1?"qualification_winner":dist===0?"qualification_final":dist===1?"qualification_semifinal":"qualification_round";
    if(Object.hasOwn(out,key)&&out[key]!==d.qualification[k])stop("Q_STAGE_COLLISION");
    out[key]=d.qualification[k];
  }
  return {main_stage:m.at(-1)??null,q_stage_count:Object.keys(out).length-m.length,validity,table:out,production_ready:false};
}
function runAward(vectors){
  const summary={positive:0,rejected:0,failures:[]};
  for(const v of vectors){
    let out,err;
    try{out=compileAward(v.template)}catch(e){err=e.message}
    if(v.error?err===v.error:!err&&Object.entries(v.expected).every(([k,x])=>out[k]===x)&&out.production_ready===false){summary[v.error?"rejected":"positive"]++}
    else summary.failures.push({name:v.name,expected:v.error??v.expected,got:err??out});
  }
  return summary;
}
function checkBinding(vectors){
 const original=vectors[0].template;
 const copied=JSON.parse(JSON.stringify(original));
 const out=compileAward(copied);
 const before=JSON.stringify(out.table);
 copied.main.champion+=1;
 if(JSON.stringify(out.table)!==before)throw Error("snapshot mutated");
 if(compileAward(copied).table.champion===out.table.champion)throw Error("revision content difference lost");
 const other=compileAward(vectors.find(v=>v.name==="same-shape-other-clock").template);
 if(JSON.stringify(other.table)!==before||other.validity===out.validity)throw Error("clock changed sporting table");
 return 3;
}
```

Extract the VECTORS JSON from the Python literal and call `runAward(vectors)` and `checkBinding(vectors)` in a JavaScript evaluator; expected `{positive:10,rejected:22,failures:[]}` and `3`. 

## 5. Acceptance and order

1. **Now (docs-only):** inspect this policy contract, preserve exact prior source references, and keep #2258 independent of Codex. Artifact review does not modify real-world packages.
2. **P1 proof, when executor exists:** execute the two docs-side Python probes on isolated pinned integration candidate; confirm source runtime imports and fixture expectations. Do not launch the historical 27-season simulation. If type or adapter test fails, record exact blocker.
3. **P2 data gate:** per 2024/25 stable ID, join approved/rights-cleared edition -> effective-dated independent award/ranking/format revisions; report exact denominator, missing required values, conflict, outlier, and approval state separately. Use an authorized private source workflow only. Synthetic data is never approved production data.
4. **P3 integration gate (owner independent):** review Gen II direct creation and explicit Draft operations when supplied by Codex. Compare the two modern year routes: standard ranked Main/Q, no-Q, group/hybrid, unranked and historical exceptions. Verify real authorized award owner, publication, Save/restart, deterministic no-duplication, correct branch and W. No blanket acceptance based on #1763.
5. **P4 extension:** review historical rule revisions by effective date; count exact resolved/approved editions and isolate exceptions. Prefer shared revisions and small targeted tests; each mandatory unresolved edition is still a pre-alpha blocker. FIFA and PSA do not inherit ATP scoring rules and FAX W61 is a regression reference, not an ATP default.

No merge, rights clearance, Master modification, or change to Codex's work. 
