# ATP · synthetic edition-binding contract proof · 17 December 2026

**Executed data-only proof of concept; not an engine or approved historical data.** Companion to [shared rule model](ATP_GEN2_RULE_MODEL_AND_INTEGRATION.md) and [offline consolidation](ATP_RESEARCH_CONSOLIDATION_REVIEW.md). No production source, package, domain logic, CI, sporting approvals or Codex branch changes. No copyrighted source text/raw dataset copied. Every identity, date, rule-table reference and test status in the fixture deliberately synthetic (year 2090+, `synthetic:` IDs). Shapes are parameterized to exercise different sizes; they are not historical ATP proposals, real point tables or playable engine profiles. This prototype is a portable specification/test oracle to migrate to the existing shared Python domain contracts after native interface review, **not an alternate JavaScript match/ranking runtime**.

## A. Scope and measured results

Ran the exact JavaScript listing below in connector-side V8, comparing expected outcomes. **31/31 assertions passed.** Not pytest or application integration. No matches, players, RNG, persistence, real calendar, points awards, entry or notifications executed. The test corpus includes:

| Scenario | Main entrants | Bracket slots | Q entrants | Q spots | Nominal nodes |
|---|---:|---:|---:|---:|---:|
| Synthetic 28 + Q16 / 4 | 28 | 32 | 16 | 4 | 39 |
| Synthetic 32 + Q16 / 4 | 32 | 32 | 16 | 4 | 43 |
| Synthetic 32 + Q24 / 6 | 32 | 32 | 24 | 6 | 49 |
| Synthetic 56 + Q28 / 7 | 56 | 64 | 28 | 7 | 76 |
| Synthetic 96 + single-round Q32 / 16 | 96 | 128 | 32 | 16 | 111 |
| Synthetic 96 + Q48 / 12 | 96 | 128 | 48 | 12 | 131 |
| Synthetic 128 + Q128 / 16 | 128 | 128 | 128 | 16 | 239 |
| Synthetic 2 groups of 4, top 2 -> KO | 8 | — | Not applicable | — | 15 |

These are arithmetic graph-node capacities, not played matches. BYEs do not count as played matches; Q elimination sections feed slots individually; no event membership or point publication is inferred. Ranked and unranked group variants share geometry. Hybrid MDE→group→KO remains **unsupported** in the reference implementation and returns an explicit blocker, not a coerced KO.

### Boundary checks actually executed

| Synthetic contract vector | Result |
|---|---|
| `geometry:ko28@1` | PASS |
| `geometry:ko32@1` | PASS |
| `geometry:ko32q24@1` | PASS |
| `geometry:ko56@1` | PASS |
| `geometry:ko96q32@1` | PASS |
| `geometry:ko96q48@1` | PASS |
| `geometry:ko128@1` | PASS |
| `groups:no-onsite-Q` | PASS |
| `groups:unranked` | PASS |
| `hybrid-not-silently-KO` | PASS |
| `missing-format-no-default` | PASS |
| `overlapping-date-policy-blocked` | PASS |
| `no-effective-policy-blocked` | PASS |
| `exact-period-boundary` | PASS |
| `wrong-period-revision` | PASS |
| `explicit-override-required` | PASS |
| `reviewed-override-keeps-base` | PASS |
| `invalid-quota` | PASS |
| `invalid-section` | PASS |
| `safe-draft-allowed` | PASS |
| `unrelated-schedule-valid` | PASS |
| `deferred-not-full-proposal` | PASS |
| `entry-required-deferred-blocked` | PASS |
| `proposal-conflict-no-default` | PASS |
| `cancelled-no-playable-geometry` | PASS |
| `unknown-status-not-cancelled` | PASS |
| `unranked-policy-cannot-emit-points` | PASS |
| `canonical-order-stable` | PASS |
| `changed-binding-invalidates-old-token` | PASS |
| `no-cross-edition-token-reuse` | PASS |
| `bad-id-draft-blocked` | PASS |

### Meaning and limitations

- Choose exactly one effective policy revision for the given test operation date; gap/overlap/wrong explicitly recorded version is a blocker. A production year has multiple rule clocks (entry deadline, seeding snapshot, result/award publication): this small proof does not implement that complexity or valid civil-day projection.
- Geometry selection is independent of historical source identity. The fixture labels and WC override are merely a compact arithmetic test. Production admission quotas belong to versioned category/entry policy plus explicit edition override, **not** to geometry as a hidden default. The fixture's simplified WC bound is not a full DA/Q/WC/SE/LE/NG/PB partition.
- Required fields represented as confirmed / deferred / conflict. Safe Draft identity check and operation-scoped prerequisite demonstration: a deferred entry field permits draft/schedule proof, blocks dependent entries and full proposal. No actual persistence/reminder or lifecycle transition. Invalid identity cannot even pass draft. Unknown source status is NOT automatically cancelled, and cancelled candidate supplies no geometry; real historical status must be sourced and explicitly reviewed. Source-rights and approval remain independent.
- `SYNTHETIC_OPERATION_READY` and `SYNTHETIC_PROPOSAL` are fixture-only proof labels, never production/sporting readiness. No real entry timing, ranking calculation, round allocation, schedule conflict, worker safety, replay, health, publication or full validation. Explicit fixture override review string does not grant actual approval. The canonical token is full sorted JSON equality demonstration (not a secure hash, signature, authenticated approval or trusted ID). Actual package review must use canonical cryptographic content identity and immutable Run snapshot authority.
- Preserve exact existing Common Rules/KO/Group contracts, tournament lifecycle, W52 conversion, scope, determinism and all Master constraints. Do not copy this reference validator into the production engine unchanged. First attach real integration tests for exact policy selection, approval invalidation, operation-scoped missing fields and immutable snapshots to shared Python package interfaces; reuse existing format geometry and award tests. No new external research or real tennis source data involved.

## B. Reproduce in a plain JS interpreter

Copy the exact code block into `synthetic_binding_contract.js` and run with Node or another ECMAScript interpreter with console support. Standard JS only, no imports, I/O beyond printing assertions, network calls or installed packages. All 31 vector results were re-executed from this listing in the connector V8 environment. A passing run validates only this reference model.

```javascript
const catalogue = {
  "formats": [
    {
      "id": "ko28@1",
      "kind": "ko",
      "main": 28,
      "bracket": 32,
      "sections": [
        4,
        4,
        4,
        4
      ],
      "wildCards": 3
    },
    {
      "id": "ko32@1",
      "kind": "ko",
      "main": 32,
      "bracket": 32,
      "sections": [
        4,
        4,
        4,
        4
      ],
      "wildCards": 3
    },
    {
      "id": "ko32q24@1",
      "kind": "ko",
      "main": 32,
      "bracket": 32,
      "sections": [
        4,
        4,
        4,
        4,
        4,
        4
      ],
      "wildCards": 3
    },
    {
      "id": "ko56@1",
      "kind": "ko",
      "main": 56,
      "bracket": 64,
      "sections": [
        4,
        4,
        4,
        4,
        4,
        4,
        4
      ],
      "wildCards": 4
    },
    {
      "id": "ko96q32@1",
      "kind": "ko",
      "main": 96,
      "bracket": 128,
      "sections": [
        2,
        2,
        2,
        2,
        2,
        2,
        2,
        2,
        2,
        2,
        2,
        2,
        2,
        2,
        2,
        2
      ],
      "wildCards": 5
    },
    {
      "id": "ko96q48@1",
      "kind": "ko",
      "main": 96,
      "bracket": 128,
      "sections": [
        4,
        4,
        4,
        4,
        4,
        4,
        4,
        4,
        4,
        4,
        4,
        4
      ],
      "wildCards": 5
    },
    {
      "id": "ko128@1",
      "kind": "ko",
      "main": 128,
      "bracket": 128,
      "sections": [
        8,
        8,
        8,
        8,
        8,
        8,
        8,
        8,
        8,
        8,
        8,
        8,
        8,
        8,
        8,
        8
      ],
      "wildCards": 8
    },
    {
      "id": "groups8@1",
      "kind": "groups",
      "groups": 2,
      "size": 4,
      "advance": 2,
      "sections": null
    },
    {
      "id": "hybrid@1",
      "kind": "hybrid",
      "groups": 8,
      "size": 3,
      "advance": 1,
      "sections": [
        4,
        4,
        4,
        4
      ]
    }
  ],
  "policies": [
    {
      "category": "test-tier-a",
      "revision": "a1",
      "from": "2090-01-01",
      "until": "2091-01-01",
      "ranked": true,
      "pointTable": "synthetic-table-a1"
    },
    {
      "category": "test-tier-a",
      "revision": "a2",
      "from": "2091-01-01",
      "until": "2092-01-01",
      "ranked": true,
      "pointTable": "synthetic-table-a2"
    },
    {
      "category": "test-unranked",
      "revision": "u1",
      "from": "2090-01-01",
      "until": "2092-01-01",
      "ranked": false,
      "pointTable": null
    }
  ]
};

function canon(value){if(value===null||typeof value!=="object")return JSON.stringify(value);if(Array.isArray(value))return "["+value.map(canon).join(",")+"]";return "{"+Object.keys(value).sort().map(k=>JSON.stringify(k)+":"+canon(value[k])).join(",")+"}";}

function clone(x){return JSON.parse(JSON.stringify(x));}

function validate(catalogue,binding,operation){
 const block=[], add=x=>{if(!block.includes(x))block.push(x)}, integer=x=>Number.isSafeInteger(x)&&x>=0,power=x=>integer(x)&&x>0&&Number.isInteger(Math.log2(x));
 if(typeof binding.editionId!=="string"||!binding.editionId.startsWith("synthetic:"))add("invalid-identity");
 // Prototype: keep a private, syntactically safe draft distinct from a resolved proposal.
 if(operation==="draft")return {status:block.length?"BLOCKED":"DRAFT_ALLOWED",blockers:block};
 if(binding.sourceStatus==="cancelled")return {status:block.length?"BLOCKED":"NOT_HELD",blockers:block};
 if(binding.sourceStatus!=="synthetic-held")add("unconfirmed-source-status");
 if(typeof binding.ruleDate!=="string"||!/^\d{4}-\d{2}-\d{2}$/.test(binding.ruleDate))add("missing-effective-date");
 const choices=catalogue.policies.filter(p=>p.category===binding.category&&p.from<=binding.ruleDate&&binding.ruleDate<p.until);
 let policy=choices.length===1?clone(choices[0]):null;
 if(!choices.length)add("policy-not-found");else if(choices.length!==1)add("policy-ambiguous");else if(binding.policyRevision!==policy.revision)add("policy-revision-mismatch");
 if(policy&&((policy.ranked===true&&typeof policy.pointTable!=="string")||(policy.ranked===false&&policy.pointTable!==null)))add("ranking-policy-invalid");
 const matching=catalogue.formats.filter(f=>f.id===binding.formatRef);
 let f=matching.length===1?clone(matching[0]):null;
 if(!matching.length)add("format-not-found");else if(matching.length!==1)add("format-ambiguous");
 if(f&&binding.override!==undefined){
  const u=binding.override;
  if(f.kind!=="ko"||u.field!=="wildCards"||u.from!==f.wildCards||!integer(u.to)||u.reason!=="synthetic-test"||u.evidence!=="synthetic-only"||u.review!=="explicit-fixture-review")add("override-unreviewed-or-invalid");
  else f.wildCards=u.to;
 }
 let geometry=null;
 if(f){
  if(f.kind==="ko"){
   if(!integer(f.main)||f.main<2||!power(f.bracket)||f.main>f.bracket||f.main<=f.bracket/2||!Array.isArray(f.sections)||!f.sections.every(n=>power(n)&&n>=2)||!integer(f.wildCards)||f.wildCards+f.sections.length>f.main)add("geometry-invalid");
   else {let q=f.sections.reduce((a,b)=>a+b,0),qSpots=f.sections.length;geometry={main:f.main,bracket:f.bracket,byes:f.bracket-f.main,qEntrants:q,qSpots,qNodes:q-qSpots,mainNodes:f.main-1,totalNodes:q-qSpots+f.main-1};}
  }else if(f.kind==="groups"){
   if(!integer(f.groups)||f.groups<1||!integer(f.size)||f.size<2||!integer(f.advance)||f.advance<1||f.advance>=f.size||!power(f.groups*f.advance)||f.groups*f.advance<2||f.sections!==null)add("geometry-invalid");
   else{let groupNodes=f.groups*f.size*(f.size-1)/2,koNodes=f.groups*f.advance-1;geometry={main:f.groups*f.size,q:"not-applicable",groupNodes,koNodes,totalNodes:groupNodes+koNodes};}
  }else add("unsupported-format");
 }
 const req={schedule:["schedule"],entry:["schedule","entry"],proposal:["schedule","entry","roundPlan","awardPolicy"]}[operation];
 if(!req)add("unknown-operation");
 for(let key of req??[]){let x=binding.fields?.[key];if(!x||x.state!=="confirmed"||typeof x.value!=="string"||!x.value.startsWith("synthetic:"))add("required:"+key);}
 if(block.length)return {status:"BLOCKED",blockers:block};
 // Canonical token is content equality demo only; production must use cryptographic digests and approval authority.
 const token=canon({binding,policy,format:f,geometry});
 return {status:operation==="proposal"?"SYNTHETIC_PROPOSAL":"SYNTHETIC_OPERATION_READY",blockers:[],geometry,ranked:policy.ranked,token};
}

function specimen(formatRef="ko28@1",overrides={}){
 return {editionId:"synthetic:edition-1",sourceStatus:"synthetic-held",category:"test-tier-a",ruleDate:"2090-06-01",policyRevision:"a1",formatRef,fields:{schedule:{state:"confirmed",value:"synthetic:windows"},entry:{state:"confirmed",value:"synthetic:entry"},roundPlan:{state:"confirmed",value:"synthetic:rounds"},awardPolicy:{state:"confirmed",value:"synthetic:awards"}},...overrides};
}

function run(catalogue){
 const results=[];const test=(id,h,expect)=>{try{let actual=h();if(!expect(actual))throw Error("unexpected result "+JSON.stringify(actual).slice(0,200));results.push({id,pass:true});}catch(e){results.push({id,pass:false,error:String(e)});}};
 const g=(format)=>validate(catalogue,specimen(format),"proposal");
 const cases=[["ko28@1",39,4,4],["ko32@1",43,0,4],["ko32q24@1",49,0,6],["ko56@1",76,8,7],["ko96q32@1",111,32,16],["ko96q48@1",131,32,12],["ko128@1",239,0,16]];
 for(let [f,n,b,q] of cases)test("geometry:"+f,()=>g(f),v=>v.status==="SYNTHETIC_PROPOSAL"&&v.geometry.totalNodes===n&&v.geometry.byes===b&&v.geometry.qSpots===q);
 test("groups:no-onsite-Q",()=>g("groups8@1"),v=>v.geometry.q==="not-applicable"&&v.geometry.totalNodes===15&&v.ranked===true);
 test("groups:unranked",()=>validate(catalogue,specimen("groups8@1",{category:"test-unranked",policyRevision:"u1"}),"proposal"),v=>v.geometry.totalNodes===15&&v.ranked===false);
 test("hybrid-not-silently-KO",()=>g("hybrid@1"),v=>v.status==="BLOCKED"&&v.blockers.includes("unsupported-format"));
 test("missing-format-no-default",()=>g("unknown"),v=>v.blockers.includes("format-not-found"));
 test("overlapping-date-policy-blocked",()=>{let x=clone(catalogue);x.policies.push({...x.policies[0],revision:"shadow"});return validate(x,specimen(),"proposal")},v=>v.blockers.includes("policy-ambiguous"));
 test("no-effective-policy-blocked",()=>validate(catalogue,specimen("ko28@1",{ruleDate:"2089-12-31"}),"proposal"),v=>v.blockers.includes("policy-not-found"));
 test("exact-period-boundary",()=>validate(catalogue,specimen("ko28@1",{ruleDate:"2091-01-01",policyRevision:"a2"}),"proposal"),v=>v.status==="SYNTHETIC_PROPOSAL");
 test("wrong-period-revision",()=>validate(catalogue,specimen("ko28@1",{ruleDate:"2091-01-01"}),"proposal"),v=>v.blockers.includes("policy-revision-mismatch"));
 test("explicit-override-required",()=>validate(catalogue,specimen("ko32@1",{override:{field:"wildCards",from:3,to:4}}),"proposal"),v=>v.blockers.includes("override-unreviewed-or-invalid"));
 const acceptedOverride={field:"wildCards",from:3,to:4,reason:"synthetic-test",evidence:"synthetic-only",review:"explicit-fixture-review"};
 test("reviewed-override-keeps-base",()=>{let before=canon(catalogue),val=validate(catalogue,specimen("ko32@1",{override:acceptedOverride}),"proposal");return [val.status,canon(catalogue)===before,val.token!==g("ko32@1").token]},v=>v[0]==="SYNTHETIC_PROPOSAL"&&v[1]&&v[2]);
 test("invalid-quota",()=>validate(catalogue,specimen("ko32@1",{override:{...acceptedOverride,to:30}}),"proposal"),v=>v.blockers.includes("geometry-invalid"));
 test("invalid-section",()=>{let x=clone(catalogue);x.formats[0].sections=[3,4];return validate(x,specimen(),"proposal")},v=>v.blockers.includes("geometry-invalid"));
 const deferred=specimen();deferred.fields.entry={state:"deferred",reason:"synthetic:not-yet-configured"};
 test("safe-draft-allowed",()=>validate(catalogue,deferred,"draft"),v=>v.status==="DRAFT_ALLOWED");
 test("unrelated-schedule-valid",()=>validate(catalogue,deferred,"schedule"),v=>v.status==="SYNTHETIC_OPERATION_READY");
 test("deferred-not-full-proposal",()=>validate(catalogue,deferred,"proposal"),v=>v.status==="BLOCKED"&&v.blockers.includes("required:entry"));
 test("entry-required-deferred-blocked",()=>validate(catalogue,deferred,"entry"),v=>v.blockers.includes("required:entry"));
 test("proposal-conflict-no-default",()=>{let x=specimen();x.fields.awardPolicy={state:"conflict"};return validate(catalogue,x,"proposal")},v=>v.blockers.includes("required:awardPolicy"));
 test("cancelled-no-playable-geometry",()=>validate(catalogue,specimen("ko28@1",{sourceStatus:"cancelled"}),"proposal"),v=>v.status==="NOT_HELD"&&!v.geometry);
 test("unknown-status-not-cancelled",()=>validate(catalogue,specimen("ko28@1",{sourceStatus:"provisional"}),"proposal"),v=>v.blockers.includes("unconfirmed-source-status"));
 test("unranked-policy-cannot-emit-points",()=>{let x=clone(catalogue);x.policies[2].pointTable="invalid";return validate(x,specimen("groups8@1",{category:"test-unranked",policyRevision:"u1"}),"proposal")},v=>v.blockers.includes("ranking-policy-invalid"));
 test("canonical-order-stable",()=>{let a=specimen(),b=Object.fromEntries(Object.entries(a).reverse());return validate(catalogue,a,"proposal").token===validate(catalogue,b,"proposal").token},v=>v===true);
 test("changed-binding-invalidates-old-token",()=>{let a=specimen();let b=clone(a);b.fields.roundPlan.value="synthetic:different-rounds";return validate(catalogue,a,"proposal").token!==validate(catalogue,b,"proposal").token},v=>v===true);
 test("no-cross-edition-token-reuse",()=>{let a=specimen(),b=specimen("ko28@1",{editionId:"synthetic:edition-2"});return validate(catalogue,a,"proposal").token!==validate(catalogue,b,"proposal").token},v=>v===true);
 test("bad-id-draft-blocked",()=>validate(catalogue,specimen("ko28@1",{editionId:""}),"draft"),v=>v.status==="BLOCKED");
 return results;
}

const results = run(catalogue);
console.log(JSON.stringify(results, null, 2));
if (results.some(x => !x.pass)) throw new Error("Synthetic vector failure");
```
