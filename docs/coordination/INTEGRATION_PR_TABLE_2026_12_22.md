# Klasifikace otevřených PR k 22. 12. 2026

Podklad k [plánu integrace](INTEGRATION_PLAN_2026_12_22.md). Stav 359 PR otevřených 22. 12. 2026 ve 20:00 (Praha).
Novější #2377 až #2382 popisuje plán.

- **Obsaženo**: kolik přidaných řádků kódu a testů daného PR (proti jeho vlastní základně, řádky delší než 12 znaků)
  je v kandidátovi #2371. U skupin A a A0 rozhoduje Git ancestry, údaj se neuvádí. „bez kódu“ znamená, že PR
  nemění `src`, `web/src`, `tools`, `scripts` ani `tests`.
- **Konflikty**: počet souborů v konfliktu při `git merge-tree` proti #2371.
- **CI**: poslední běh na hlavě PR. „bez Fast CI“ znamená, že souhrnná úloha Fast CI Final na hlavě není.
- Skupiny E, D a T vznikly z obsahu diffu, popisu a nepřítomnosti kódu v řetězci, ne z hloubkového review každého PR.
- #2164 a #2368 podle rozhodnutí Radima z 22. 12. zůstávají otevřené bez ohledu na skupinu.

## A · součást kandidáta #2360 (67)

| PR | SHA | Základna | Obsaženo | Konflikty | CI | Název |
| --- | --- | --- | --- | --- | --- | --- |
| #2360 | `fb734d9d9` | `work/gen2-absent-slot-source-20261222` | ancestry | 0 | zelené | EXPERIMENT — full FAX four-change acceptance and timing telemetry — DO NOT MERGE |
| #2359 | `ed3c0de1e` | `work/gen2-native-early-three-20261222` | ancestry | 0 | zelené | Gen II: reuse frozen match slot when prospect source is absent (HOLD) |
| #2358 | `c21643314` | `work/gen2-managed-native-entry-20261222` | ancestry | 0 | zelené | Gen II: compose slot, transition and confirmation optimizations on native Admin (HOLD) |
| #2357 | `79d0426b7` | `work/gen2-composed-acceptance-20261221` | ancestry | 0 | zelené | Gen II: direct managed Admin entry and no legacy layout/API requests (HOLD) |
| #2356 | `8019e5b7f` | `codex/2352-windows-history` | ancestry | 0 | zelené | Gen II: composed Restore, Saved export and Windows diagnostic acceptance candidate |
| #2354 | `57af2ff8d` | `codex/2352-windows-history` | ancestry | 0 | zelené | Gen II: integrate historical Finals Restore verification and guard concurrent source changes |
| #2353 | `0e136dd61` | `codex/2350-admin-projection` | ancestry | 0 | zelené | Generation II na Windows — rychlejší otevření, Restore a souběžné čtení historie FAX (#2352) |
| #2351 | `e61aa93f8` | `codex/2348-saved-recovery` | ancestry | 0 | zelené | Gen II • Rychlejší první zobrazení Adminu a ověřování uzavřených edic (#2350) |
| #2349 | `af4f8155e` | `work/gen2-benchmark-evidence-ci-scope-20261221` | ancestry | 0 | zelené | Gen II • Rychlejší otevření Saved kariér, ověření Finals a Restore (#2348) |
| #2347 | `6face151e` | `codex/2345-entry-draw` | ancestry | 0 | zelené | Gen II CI: classify reviewed endurance and Entry/Draw benchmark JSON evidence |
| #2346 | `70f3c1672` | `work/gen2-overnight-endurance-20261221` | ancestry | 0 | červené | Gen II — reuse authenticated Entry and Draw evidence within one command (#2345) |
| #2344 | `baaec90d8` | `work/gen2-slot-effect-roster-index-20261220` | ancestry | 0 | červené | Gen II: overnight FAX endurance & memory scaling harness and 2026-12-21 results |
| #2342 | `e72b5657d` | `work/gen2-slot-canonical-field-blocks-20261220` | ancestry | 0 | zelené | Gen II: index the frozen roster once for bulk slot match effects |
| #2340 | `3e553dafb` | `work/gen2-finals-championship-identity-contract-20261220` | ancestry | 0 | zelené | Gen II: batch canonical field encoding around authenticated slot result bytes |
| #2339 | `234173b1b` | `work/gen2-critical-node-contract-continuity-20261220` | ancestry | 0 | zelené | Gen II: preserve championship edition identity in Finals acceptance tests |
| #2338 | `620b740bb` | `work/gen2-benchmark-import-isolation-20261220` | ancestry | 0 | červené | Gen II CI: preserve 18 reviewed critical cases without non-applicable skips |
| #2337 | `366a892eb` | `codex/gen2-deep-perf` | ancestry | 0 | červené | Gen II: isolate FAX benchmark import from critical test environment |
| #2336 | `d7d60bfc2` | `work/gen2-rng-two-part-parity-20261220` | ancestry | 0 | červené | Gen II: reuse Draw verification and terminal match hashes within each L5 slot command |
| #2333 | `ba2f0bc79` | `work/gen2-slot-edition-index-20261220` | ancestry | 0 | červené | Gen II: preserve exact child-seed identity for two-part custom IDs |
| #2332 | `07ae8c416` | `work/gen2-finals-grouped-match-read-20261220` | ancestry | 0 | červené | Gen II: index shared frozen slots once per Edition projection |
| #2330 | `ef74a9a86` | `work/gen2-cold-open-receipt-batch-20261220` | ancestry | 0 | červené | Gen II: group authenticated direct-entry championship reads |
| #2329 | `5d588faec` | `work/gen2-performance-combined-20261220` | ancestry | 0 | červené | Gen II: batch authenticated Draw receipt history during cold open |
| #2328 | `dbe1aad99` | `work/gen2-fax-v03-multi-season-benchmark-20261220` | ancestry | 0 | červené | HOLD — combined Gen II performance review (#2324–#2327) |
| #2323 | `5ce055306` | `work/gen2-fax-v03-multi-season-template-20261220` | ancestry | 0 | červené | Gen II: multi-season FAX benchmark v4 and deterministic resume |
| #2322 | `008dace11` | `work/gen2-multiple-finals-reservations-20261220` | ancestry | 0 | červené | Gen II: repeat reviewed FAX reference template across seasons |
| #2321 | `22ba405e0` | `work/gen2-chronological-finals-prefix-closure-20261220` | ancestry | 0 | červené | Gen II: independent multi-season native Finals reservations |
| #2320 | `8bece9dfd` | `work/gen2-historical-finals-expired-awards-20261220` | ancestry | 0 | červené | Gen II: opt-in chronological hybrid scheduling and prefix closure |
| #2319 | `4cebc617b` | `work/gen2-fax-v03-native-full-season-benchmark-20261220` | ancestry | 0 | červené | Gen II: retain historical Finals admission after ranking awards expire |
| #2318 | `3cc44b571` | `work/gen2-native-finals-group-execution-20261220` | ancestry | 0 | červené | Gen II: run native 76-edition FAX benchmark against Saved Finals |
| #2317 | `328398146` | `work/gen2-native-finals-race-admission-20261220` | ancestry | 0 | červené | Gen II: integrate Saved Finals selection with shared group Draw and native slots |
| #2316 | `3751c34af` | `integration/gen2-fax-v03-native-finals-reservation-20261220` | ancestry | 0 | červené | Gen II: freeze package-owned Finals Race and initial admission on Saved cutoff |
| #2315 | `3463fd4ab` | `work/gen2-private-native-saved-audit-20261220` | ancestry | 0 | červené | Gen II: integrate verified diagnostics and own the Finals reservation in native packages |
| #2312 | `1f007fcce` | `integration/gen2-fax-v03-review-checkpoint-20261220` | ancestry | 0 | červené | Gen II: verify pinned private native Saved snapshots without source writes |
| #2311 | `938abc6e2` | `antigravity/fax-full-season-integration` | ancestry | 0 | červené | Gen II FAX v0.3 — isolated integration review checkpoint #2306–#2310 (HOLD) |
| #2305 | `a71c42f39` | `buuk` | ancestry | 0 | červené | [DRAFT] Gen II Native FAX v0.3 Full-Season Integration & Benchmark (76 Tournaments, 1,040 Players, 61 Weeks) |
| #2304 | `2254db06d` | `buuk` | ancestry | 0 | bez Fast CI | perf(bench): add 1,040-player Gen II L5 whole-pipeline scalability harness (1.57x combined #2300-#2303) |
| #2303 | `76f381bfa` | `buuk` | ancestry | 0 | bez Fast CI | perf(core): cache per-scope blake2b prefix hashers in DeterministicRng.derive (1.52-1.68x) |
| #2302 | `2a4e9fe84` | `buuk` | ancestry | 0 | bez Fast CI | perf(domain): optimize sporting weekly development (4.57x) and Official Ranking (1.69x) for 1,000+ players |
| #2301 | `44738cc0d` | `buuk` | ancestry | 0 | bez Fast CI | perf(gen2): optimize StreamShare interning, canonical join_object, and C++17 _g2_canonical (up to 3.34x) |
| #2300 | `964cf2ad9` | `buuk` | ancestry | 0 | bez Fast CI | MatchEngine: deterministic hot-loop optimization (−28.7% wall time, exact SHA-256 parity) |
| #2298 | `41c0a68a6` | `buuk` | ancestry | 0 | bez Fast CI | Gen II Resilience Phase 2: rollback-safe L5 guards, fault-injection tests, and coordination diff |
| #2297 | `45f9cb6dc` | `buuk` | ancestry | 0 | bez Fast CI | Track C: Gen II L5 read-only storage health verifier and fault-injection resilience tests |
| #2296 | `33dc58ac7` | `buuk` | ancestry | 0 | bez Fast CI | Track B: opt-in ASan/UBSan checks, fuzz boundaries, and Memray/tracemalloc profiler (#2255) |
| #2295 | `beb7bc67f` | `buuk` | ancestry | 0 | bez Fast CI | Track A: reject incompatible out-of-range Calendar event imports (#2107) |
| #2294 | `b3e1f0e49` | `work/gen2-native-portfolio-reviewed-wild-cards` | ancestry | 0 | červené | Gen II: initial Qualification wild cards in reviewed general native portfolios |
| #2293 | `0be4f4626` | `work/gen2-native-portfolio-general-knockout-geometry` | ancestry | 0 | červené | Gen II: reviewed multiple Main wild cards for general knockout geometry |
| #2292 | `3e9b8683e` | `work/gen2-native-portfolio-explicit-round-schedule` | ancestry | 0 | červené | EXPERIMENT — data-driven classic Main and Qualification geometry |
| #2291 | `a64529510` | `work/gen2-native-portfolio-cross-week` | ancestry | 0 | červené | EXPERIMENT — explicit dated rounds across W61 automatic portfolio weeks |
| #2290 | `4daf73e3f` | `work/gen2-native-portfolio-mixed-geometry` | ancestry | 0 | červené | EXPERIMENT — automatic native Entry with reviewed cross-week play |
| #2289 | `8dad951c5` | `work/gen2-native-calendar-portfolio-size` | ancestry | 0 | červené | EXPERIMENT — mixed standard and padded Q/Main automatic Entry portfolio |
| #2288 | `a7018f8c0` | `work/gen2-shared-entry-field-cutoff` | ancestry | 0 | červené | EXPERIMENT — data-driven native calendar portfolio cardinality |
| #2287 | `5ccf56985` | `work/gen2-native-portfolio-preseason` | ancestry | 0 | červené | EXPERIMENT — shared calendar Entry cutoff and field admission |
| #2286 | `8b9604674` | `work/gen2-shared-calendar-entry-slot` | ancestry | 0 | červené | EXPERIMENT — native Entry Portfolio across real Season Transition |
| #2285 | `0274afdf5` | `work/fax-v03-gen2-second-main-close` | ancestry | 0 | červené | EXPERIMENT — source-neutral Gen II calendar Entry slot shared by FAX and native W52 |
| #2284 | `beaedb4fa` | `work/fax-v03-gen2-automatic-first-main` | ancestry | 0 | červené | EXPERIMENT — FAX v0.3 W58 automatic Main re-evaluation and four Main closes |
| #2283 | `3faec6c29` | `work/fax-v03-gen2-first-main-entry` | ancestry | 0 | červené | EXPERIMENT — FAX v0.3 automatic first Main Entry (v4 unlocated) |
| #2282 | `faeb54e3a` | `work/fax-v03-gen2-preseason-publication` | ancestry | 0 | červené | EXPERIMENT — FAX v0.3 native first Main Entry applications (v3) |
| #2281 | `1cb654dea` | `work/fax-v03-gen2-saved-source` | ancestry | 0 | červené | FAX v0.3: publish all 76 planned editions through actual native preseason |
| #2280 | `92ff28ba7` | `verify/fax-v03-gen2-source-base` | ancestry | 0 | červené | FAX v0.3: authenticate reviewed source in parentless native Gen II |
| #2270 | `42719e17f` | `buuk` | ancestry | 0 | červené | [DRAFT / DO NOT MERGE] Phase 12 — consolidated Gen II boundaries, FAX W3 and calibrated Fast CI |
| #2269 | `958775f6e` | `ci/phase12-host-platform-diagnostics-20261218` | ancestry | 0 | zelené | [DRAFT / DO NOT MERGE] Phase 12 — FAX W3 + source-pinned split + schema 5 host qualification |
| #2267 | `c3e705443` | `work/phase12-gen2-rng-restore-integration-20261218` | ancestry | 0 | červené | Phase 12 · balance 13 critical shards with reviewed isolated-case placement (HOLD) |
| #2266 | `25ca84e35` | `ci/phase11-managed-viewer-receipt-20261218` | ancestry | 0 | zelené | Phase 12 · integrate signed weekly RNG v2 and exact native-genesis Restore (HOLD) |
| #2264 | `b17bd872a` | `work/phase11b-native-viewer-players-20261218` | ancestry | 0 | jiné selhání | Phase 11B — focused native Viewer real Chromium and Saved lineage acceptance |
| #2263 | `24e6a8a06` | `dot/gen2-overnight-clean-20261218` | ancestry | 0 | bez Fast CI | Phase 11B — Native L5 Saved Viewer: public player roster and exact player navigation |
| #2262 | `7615b0383` | `work/phase10-runtime-consolidation` | ancestry | 0 | jiné selhání | Phase 11A · Consolidate Phase 10K and verified overnight native Gen II product |
| #2261 | `c2b20fa89` | `buuk` | ancestry | 0 | jiné selhání | Phase 9 and Phase 10A/B · Consolidate the native Gen II runtime |

## A+ · v řetězci nad #2360 (do #2371) (5)

| PR | SHA | Základna | Obsaženo | Konflikty | CI | Název |
| --- | --- | --- | --- | --- | --- | --- |
| #2371 | `84ddcd2d7` | `work/gen2-early-w14-composed-20261222` | ancestry | 0 | zelené | Gen II HOLD — explicitly invalidate terminal projections on Saved head reload; warm Restore and continuation regression |
| #2367 | `e59192f5a` | `work/gen2-runner-calibration-20261222` | ancestry | 0 | zelené | EXPERIMENT — bounded terminal and ranking projection reuse in native transition — DO NOT MERGE |
| #2363 | `e7063b788` | `work/gen2-blob-compression-proof-20261222` | ancestry | 0 | zelené | EXPERIMENT — runner-aware benchmark evidence and identical-source FAX A/A — DO NOT MERGE |
| #2362 | `cfb0e1aca` | `work/gen2-feeder-source-reuse-20261222` | ancestry | 0 | zelené | EXPERIMENT — lossless L5 compression screening on generated FAX — DO NOT MERGE |
| #2361 | `081fc1f28` | `work/gen2-four-full-20261222` | ancestry | 0 | zelené | EXPERIMENT — exact scoped feeder source reuse for early FAX — DO NOT MERGE |

## A0 · už v buuk (2)

| PR | SHA | Základna | Obsaženo | Konflikty | CI | Název |
| --- | --- | --- | --- | --- | --- | --- |
| #1810 | `bb0cfdbfa` | `claude/ecstatic-davinci-qpie07` | ancestry | 0 | červené | Draft: one canonical runtime JSON encoding per native read (W52 A/B) |
| #1809 | `ebbe995b3` | `claude/ecstatic-davinci-qpie07` | ancestry | 0 | bez Fast CI | Draft: reuse hash-verified Saved payload in native progress (W52 measured) |

## B · obsah převzat, navrženo zavřít (48)

| PR | SHA | Základna | Obsaženo | Konflikty | CI | Název |
| --- | --- | --- | --- | --- | --- | --- |
| #2369 | `4eb3edd7f` | `work/gen2-runner-calibration-20261222` | 475/475 | 0 | zelené | EXPERIMENT — compose S0 encoding and narrowed terminal projection reuse; W14 ABBA — DO NOT MERGE |
| #2355 | `d4bb27b28` | `codex/2352-windows-history` | bez kódu | 0 | zelené | Gen II acceptance: run compact Saved export against fresh production frontend |
| #2327 | `eeb231d80` | `work/gen2-fax-v03-multi-season-benchmark-20261220` | 131/131 | 1 | červené | Gen II: release stale replay slot graphs and cap encoded-match retention |
| #2326 | `b46c14007` | `work/gen2-fax-v03-multi-season-benchmark-20261220` | 81/81 | 1 | červené | Gen II: bounded authenticated window decode on reopen |
| #2325 | `c458b1929` | `work/gen2-fax-v03-multi-season-benchmark-20261220` | 268/268 | 0 | červené | Gen II: reuse slot roster indexes and fold terminal effects once |
| #2324 | `4860a893a` | `work/gen2-fax-v03-multi-season-benchmark-20261220` | 167/193 | 4 | červené | Gen II: stream authenticated Edition batches for Finals and reopen |
| #2314 | `1c1e87b8f` | `antigravity/fax-full-season-integration` | 215/217 | 1 | červené | Native groups: explicit same-week global slot geometry |
| #2313 | `914eec07f` | `antigravity/fax-full-season-integration` | 299/299 | 0 | červené | Diagnose initial Entry opportunity from frozen ranking and Draw evidence |
| #2309 | `5f75d5c2c` | `antigravity/fax-full-season-integration` | 129/129 | 2 | červené | FAX v0.3 runner: never delete existing careers or overwrite evidence |
| #2308 | `ce9625e42` | `antigravity/fax-full-season-integration` | 248/248 | 0 | červené | FAX v0.3: require Saved cutoff and canonical Finals qualification evidence |
| #2307 | `7117e1484` | `antigravity/fax-full-season-integration` | 183/183 | 0 | červené | Gen II: isolate prepared public reviews and preserve terminal ranking validation |
| #2306 | `5ca27c26a` | `antigravity/fax-full-season-integration` | 6/6 | 1 | červené | Gen II integration: collect calendar tamper contracts without inapplicable skips |
| #2279 | `d4db76ad7` | `work/fax-v03-qualification-wild-cards` | 432/432 | 0 | bez Fast CI | FAX v0.3: reviewed Q/Main points and scheduled terminal ranking projection |
| #2278 | `754fbd0c0` | `work/fax-v03-finals-authorities` | 346/346 | 0 | bez Fast CI | FAX v0.3: versioned initial Qualification WC admission and canonical draws |
| #2277 | `b256cac89` | `work/fax-v03-canonical-round-schedule` | 531/531 | 0 | bez Fast CI | [DRAFT / HOLD] FAX v0.3 — bind Finals Race, groups, crossings and normal awards |
| #2276 | `8cb0dd4e3` | `work/fax-v03-publication-boundary` | 291/291 | 0 | bez Fast CI | FAX v0.3: adapt all reviewed play days to canonical cross-week round schedules |
| #2275 | `006bf5aec` | `work/fax-v03-preseason-entry-plan` | 301/301 | 0 | bez Fast CI | [DRAFT / HOLD] FAX v0.3 — bound preseason preview and real Saved publication boundary |
| #2274 | `2cf37b971` | `work/fax-v03-calendar-preview` | 210/210 | 2 | bez Fast CI | [DRAFT / HOLD] FAX v0.3 — map preseason announcement and Entry to the Run clock |
| #2273 | `81de8765a` | `work/fax-reference-v03-structural` | 305/307 | 1 | bez Fast CI | FAX v0.3: project the 75 ordinary editions into a blocked Calendar Package preview |
| #2272 | `966f39b9b` | `buuk` | 601/601 | 0 | jiné selhání | [DRAFT / HOLD] FAX v0.3 — independent 76-edition structural reference and contracts |
| #2268 | `d4038905a` | `ci/phase12-host-platform-diagnostics-20261218` | 12504/12507 | 20 | červené | Phase 12 · integrate source-authenticated Managed native FAX W3 (HOLD) |
| #2257 | `f21a23333` | `buuk` | 6991/7068 | 11 | červené | Test Suite 2.2 · consolidate backend evidence and fail-closed frontend selection |
| #2253 | `5331956b7` | `work/phase9-gen2-consolidated` | 102/102 | 53 | bez Fast CI | Fix stock Restore of native-only calendar Tour and sporting checkpoint |
| #2251 | `31ca3aebd` | `work/phase9-gen2-consolidated` | 224/224 | 56 | bez Fast CI | Gen II Admin: retain completed seasons from authenticated Saved history (#2246) |
| #2234 | `3226224ef` | `work/phase8-fax-v6-window-20261214` | 117/118 | 60 | bez Fast CI | Gen II Phase 8 / Authenticate the W61 Finals selection again before Saved Draw adoption |
| #2232 | `87b6cf537` | `work/phase8-fax-s2-20261214` | 280/280 | 54 | bez Fast CI | Phase 8 · Svázat přihlášky W2 s původním potvrzením W1 a oběma uzávěrkami Main |
| #2230 | `ff84826ed` | `work/phase8-admin-overlap-20261214` | 194/195 | 60 | bez Fast CI | Phase 8 · Ověřit uzavřené edice po Save bez opakovaného výpočtu celé historie |
| #2229 | `5311c2e0d` | `buuk` | 237/260 | 3 | bez Fast CI | Test Suite 2.2 / Fail closed on lost frontend diffs and direct test removal |
| #2223 | `a36cabb07` | `buuk` | 6753/6807 | 9 | bez Fast CI | [Suite 2.2] Verify current critical evidence and guard mixed PR selection |
| #2220 | `7d041fd47` | `work/phase8-w60-confirmation-20261214` | 169/176 | 64 | bez Fast CI | Phase 8 · Recheck championship bytes and reuse bounded negative membership at a clean Saved view |
| #2218 | `6926b38db` | `work/phase8-history-ownership-20261214` | 263/263 | 65 | bez Fast CI | Phase 8 · Revalidate closed ranking and submission evidence after SQLite changes |
| #2215 | `a0c6df7ea` | `work/phase6-unified-20261214` | 117/117 | 63 | bez Fast CI | Gen II Phase 8 · Verify requested contribution pages once per shared segment |
| #2214 | `593001065` | `buuk` | 52/52 | 1 | bez Fast CI | Phase 8 · Compute ordinal weeks directly and group disciplinary zeros by player |
| #2213 | `2b676f9aa` | `work/phase6-unified-20261214` | 42/45 | 64 | bez Fast CI | Phase 8 · Start the opt-in Admin without loading the stock router tree |
| #2212 | `8d6b2d11e` | `work/phase6-unified-20261214` | 180/184 | 63 | bez Fast CI | Phase 8 · FAX / Odmítnout neúplný opakovaný příkaz bez přepsání historie |
| #2211 | `8a1a00b48` | `work/phase8-fax-s2-20261214` | 334/336 | 61 | bez Fast CI | Phase 8 · Rehearse parallel W61 Finals and S2 Entry with three required Draws |
| #2210 | `0d03e4b8b` | `work/phase8-finals-evidence-20261214` | 124/124 | 63 | bez Fast CI | Phase 8 · Bind the complete W60 announcement and published award components |
| #2208 | `241f8bda4` | `work/phase6-unified-20261214` | 51/51 | 63 | bez Fast CI | Phase 8 · ověřit každý slot před zápisem i při jednotlivém zápasu a vypnutém opětovném použití |
| #2206 | `035ac929f` | `work/phase6-unified-20261214` | 163/164 | 63 | bez Fast CI | Gen II · Phase 8 — bind Saved heads to their branches and guard fork, Restore and migration |
| #2205 | `c55f9b230` | `work/phase6-unified-20261214` | 730/731 | 59 | bez Fast CI | Phase 8 · Opt-in FAX S2 calendar, cross-season Entry and isolated Finals authorities |
| #2204 | `7e726802a` | `work/phase6-unified-20261214` | 265/276 | 60 | bez Fast CI | Gen II · Phase 8 — keep Admin responsive through serial history and failed worker fallback |
| #2202 | `ffc0d4a5d` | `work/phase8-history-ownership-20261214` | 165/174 | 64 | bez Fast CI | Phase 8 · Verify Finals evidence once per confirmed command |
| #2201 | `05f599fa8` | `work/phase6-unified-20261214` | 183/185 | 62 | bez Fast CI | Phase 8 · FAX / Ověřit veřejný žebříček jednou pro edici a týden v příkazu |
| #2200 | `007fcb8c2` | `work/phase6-unified-20261214` | 152/152 | 62 | bez Fast CI | Phase 8 · FAX / Ověřit původ každé přihlášky před losem a živou kvalifikací |
| #2199 | `da8e9fc46` | `work/phase6-unified-20261214` | 42/46 | 64 | bez Fast CI | Gen II Phase 8 · sestavit ověřený slot bez mezikopií celých zápasů |
| #2198 | `0bfae841d` | `work/phase6-unified-20261214` | 203/212 | 64 | bez Fast CI | Phase 8 · Reauthenticate closed history after Restore and bind the actual title match |
| #2196 | `8af2555fd` | `work/phase6-unified-20261214` | 85/93 | 66 | bez Fast CI | Gen II Phase 8 · Stream authenticated tournament bytes in cold Admin history |
| #2195 | `174781d2b` | `buuk` | 65/65 | 0 | bez Fast CI | Saved inspection / Reduce defensive copy overhead of authenticated private projections |

## B2 · převzato v přepracované podobě, zavřít po namátkové kontrole (26)

| PR | SHA | Základna | Obsaženo | Konflikty | CI | Název |
| --- | --- | --- | --- | --- | --- | --- |
| #2335 | `2b451b32c` | `work/gen2-rng-two-part-parity-20261220` | 175/180 | 3 | červené | Gen II acceptance: restore historical Finals without future-history leakage |
| #2310 | `7e58e4d23` | `antigravity/fax-full-season-integration` | 80/102 | 2 | červené | FAX v0.3 runner: separate persisted cumulative counts from session and Finals telemetry |
| #2265 | `80fc876b8` | `ci/phase9-selection-evidence` | 295/318 | 11 | červené | Test Suite 2.2: qualify rolling Linux runner images without downgrading evidence |
| #2260 | `88579ca41` | `work/phase10-gen2-native-creation` | 316/341 | 65 | jiné selhání | Phase 10B · Play the first ranked tournament from native Gen II creation |
| #2259 | `41a33dd11` | `work/phase9-gen2-shared-contracts-checkpoint` | 603/642 | 65 | bez Fast CI | Phase 10: create a new Gen II Tour directly in L5 |
| #2254 | `637396937` | `fix/phase9-native-restore-without-standalone-match` | 6920/6965 | 62 | jiné selhání | Phase 9: Gen II shared Saved and native fork contracts — cumulative checkpoint |
| #2247 | `461c2c38d` | `buuk` | 18190/18299 | 54 | jiné selhání | Phase 9: consolidate the exact tested Gen II Phase 8 integration |
| #2189 | `60c378bf2` | `buuk` | 14089/14371 | 63 | jiné selhání | Phase 6 / Unified Gen II Admin, FAX Finals and private career restore (internal, do not merge) |
| #2169 | `924b982ac` | `buuk` | 9910/10076 | 42 | jiné selhání | Integrate native FAX prestart and sporting root with Gen II Saved Draw and direct W7 replay |
| #2124 | `ad8646d6a` | `work/native-opening-main-009-011-20261212` | 438/474 | 61 | bez Fast CI | Native Tour · one signed W1 slot for 008–012 with public notice and W2 ranking continuity |
| #2122 | `0bba487ea` | `work/native-entry-w1-qualification-20261212` | 447/463 | 60 | bez Fast CI | Native Entry · preserve simultaneous YW36 Main for 009/010 and bind the W1 publication review |
| #2120 | `9fe342b72` | `work/fax-main-008-live-week-one` | 553/621 | 56 | bez Fast CI | Native Tour · close live Qualification after pre-Run Main and persist the W1 field |
| #2111 | `9700072ab` | `codex/fax-005-007-native` | 230/277 | 54 | bez Fast CI | FAX 008 · uložit Main a poslední předstartovní pořadí, předat kvalifikaci do W1 |
| #2109 | `684cf199d` | `feat/fax-regular-entry-dates-20261212` | 325/347 | 53 | jiné selhání | Prepare FAX 005–007 in a new test history and exercise native play to W6 |
| #2108 | `1b0d0f51a` | `codex/fax-003-prestart-review` | 162/169 | 51 | bez Fast CI | FAX 005–079 · rozvrh přihlášek a předání předhistorie do W1 v nové testovací kopii |
| #2101 | `c454f401a` | `codex/fax-native-opening-transition` | 980/1088 | 49 | bez Fast CI | Prepare approved FAX 003/004 histories and continue the native Tour from W2 |
| #2098 | `ac9198bf0` | `codex/fax-001-prestart-sources` | 613/678 | 46 | bez Fast CI | [Draft] FAX 001/002 through native Tour, Week Transition and Saved W2 |
| #2095 | `3e9222d23` | `codex/prestart-entry-validation` | 1771/1902 | 37 | bez Fast CI | FAX 001/002 – od předstartovních rozhodnutí přes skutečnou Q/Main po publikaci W2 |
| #2091 | `23a072ccc` | `feat/fax-finals-native-main-schedule-20261211` | 221/237 | 10 | bez Fast CI | FAX Finals: derive Main-only feeders from the Saved Race and Draw |
| #2089 | `0851a2407` | `test/atp-w52-canonical-dependencies-20261211` | 45/48 | 4 | bez Fast CI | FAX Finals: version the native Main-only round schedule |
| #2086 | `99adbe6f1` | `codex/prestart-entry-eligibility` | 556/596 | 21 | červené | Entry 3 · Validate every frozen application atomically under its recorded policy |
| #2085 | `1a5083b14` | `codex/prestart-entry-time` | 526/571 | 16 | červené | Entry 2 · Verify dated v87 decisions for applications and definitive WCs |
| #2083 | `18e84ee31` | `buuk` | 681/702 | 8 | jiné selhání | Entry 1 · Prestart clock, historical announcement and exact published ranking |
| #2080 | `543ac9c7a` | `fix/fax-reference-points-preflight-20261211` | 275/282 | 6 | bez Fast CI | Bind the approved pre-start plan to the copied FAX season and reject W1 substitution |
| #2075 | `066b4fc8d` | `buuk` | 322/324 | 6 | bez Fast CI | fix(fax): validate the physical Gold draw before copying the reference season |
| #1804 | `47c08a810` | `buuk` | 297/330 | 8 | jiné selhání | Draft: MatchEngine ~13–24% faster with byte-identical results (no rule/RNG/seed change) |

## C · integrovat po kandidátovi (6)

| PR | SHA | Základna | Obsaženo | Konflikty | CI | Název |
| --- | --- | --- | --- | --- | --- | --- |
| #2376 | `6ca5d94fb` | `work/gen2-terminal-cache-restore-20261222` | 5/87 | 0 | bez Fast CI | [DRAFT · HOLD] Gen II — defer incomplete Next Match slot bytes until closure or Save |
| #2299 | `7577c4936` | `buuk` | 3/396 | 1 | červené | Security Hardening 1.0: shared safe config path loader and API error sanitizer (#2250) |
| #2110 | `cc3c5e323` | `buuk` | 19/587 | 1 | jiné selhání | Review Calendar dates on the target Run before copying or excluding events (#2107) |
| #2097 | `9d3789779` | `buuk` | 4/104 | 0 | jiné selhání | Reuse validated Run Package spans during cold Saved history reads |
| #2094 | `5c3952ad3` | `buuk` | 8/119 | 0 | bez Fast CI | Fix ATP sporting profiles and Saved preview across December–January |
| #2090 | `c098f3d8e` | `buuk` | 0/79 | 0 | jiné selhání | Report canonical Q and Main awards in signed season summaries |

## H · správné, ale bez prokázaného zrychlení, odložit (6)

| PR | SHA | Základna | Obsaženo | Konflikty | CI | Název |
| --- | --- | --- | --- | --- | --- | --- |
| #2374 | `0b511be7f` | `work/gen2-terminal-cache-restore-20261222` | 1/220 | 0 | zelené | EXPERIMENT — avoid repeated canonical attribute group scans in self-perception — DO NOT MERGE |
| #2373 | `9350297d1` | `work/gen2-terminal-cache-restore-20261222` | 2/136 | 0 | zelené | EXPERIMENT — reuse exact Edition hash within canonical award projection — DO NOT MERGE |
| #2365 | `e5af24081` | `work/gen2-runner-calibration-20261222` | 4/320 | 0 | zelené | EXPERIMENT — operation-local checked seed membership for FAX and scheduled draws — DO NOT MERGE |
| #2364 | `be0fa72b6` | `work/gen2-runner-calibration-20261222` | 2/257 | 0 | zelené | EXPERIMENT — typed cross-week slot round positions and calibrated ABBA — DO NOT MERGE |
| #2343 | `52bdf99e3` | `work/gen2-slot-effect-roster-index-20261220` | 0/114 | 0 | zelené | Gen II experiment: avoid hierarchy wrapper allocation on draw-only match RNG leaves |
| #2334 | `6e65eaafa` | `work/gen2-rng-two-part-parity-20261220` | 3/82 | 0 | červené | Gen II: reduce allocations in two-player rally evidence verification |

## D · samostatný směr, rozhoduje Radim (38)

| PR | SHA | Základna | Obsaženo | Konflikty | CI | Název |
| --- | --- | --- | --- | --- | --- | --- |
| #2207 | `a8342ebdf` | `work/phase7-private-recovery-20261214` | 0/2939 | 63 | bez Fast CI | Gen II storage / Immutable checkpoint packs, verified recovery and project budget |
| #2194 | `55cdd2ce8` | `work/phase6-unified-20261214` | 0/367 | 63 | bez Fast CI | Gen II / Private checkpoint compression, deduplication and pinned retrieval pilot |
| #2128 | `e6666a633` | `data/fifa-earth-africa-endpoint-review-20261212` | 4/301 | 0 | bez Fast CI | FIFA Earth • Separate report years from events in Hong Kong, Macau and Chinese Taipei |
| #2126 | `8c0667912` | `data/fifa-earth-qatar-source-chronology-20261212` | 1/402 | 0 | jiné selhání | FIFA Earth • Review four African histories and explain long flat intervals |
| #2125 | `5a2ff2d0c` | `data/fifa-earth-emirates-american-samoa-20261212` | 0/180 | 0 | bez Fast CI | FIFA Earth • Separate Qatar membership stages and remove 24 unclassified period overlaps |
| #2123 | `7fe74f5c0` | `data/fifa-earth-jump-review-20261212` | 0/187 | 0 | jiné selhání | FIFA Earth • Bound UAE and American Samoa sources and separate provisional status from ratification |
| #2121 | `8f46ece98` | `data/fifa-earth-timor-reports-20261212` | 0/294 | 0 | jiné selhání | FIFA Earth • review all 20 remaining jumps and correct four histories’ evidence |
| #2118 | `9a0ab784c` | `data/fifa-earth-four-histories-20261212` | 0/152 | 0 | bez Fast CI | FIFA Earth • correct Timor-Leste source chronology without altering ratings |
| #2116 | `1a3351a3a` | `data/fifa-earth-evidence-20261212` | 2/249 | 0 | jiné selhání | FIFA Earth • review 2026 jumps and dated evidence in four retrospective histories |
| #2115 | `3d21296a4` | `buuk` | 14/569 | 1 | jiné selhání | test(acceptance): verify the 1,000-player Admin Shell against retained Saved state |
| #2103 | `52bd9e6de` | `integration/fax-finals-b0eff3b01` | 3/327 | 56 | bez Fast CI | [Draft] Publish the FAX W60 Finals notice before native W61 Draw adoption |
| #2102 | `c8cb7b4a6` | `buuk` | 0/4841 | 0 | bez Fast CI | Real PSA Squash – návrh balíčků a syntetická mužská sezona W52 |
| #2100 | `ed26f3a9c` | `buuk` | 5/2400 | 0 | jiné selhání | fix(fifa): enforce survey publication dates across all 250 histories and correct evidence in 183 |
| #2084 | `93cf1df39` | `feat/fax-reviewed-opening-plan-20261211` | 351/1906 | 7 | bez Fast CI | Prepare a reviewed FAX Finals Edition and check the full 80-event season plan |
| #2081 | `7fa19b9fc` | `buuk` | 14/8568 | 3 | jiné selhání | Player Package V0.1: staged CSV/XLSX sources and independent Run application |
| #2079 | `8b50026fe` | `buuk` | 1/129 | 2 | jiné selhání | Enable same-week native Ranked Q/Main awards on W52 |
| #2076 | `1a7af1e3a` | `buuk` | 39/1542 | 3 | jiné selhání | [Integration test] Saved rankings and manual attribute edits on one native fork |
| #2074 | `a21abd063` | `buuk` | 0/130 | 0 | jiné selhání | test(atp): reproduce the cold W01 1991 Inspect on current buuk |
| #2073 | `386882e46` | `feat/atp-earth-grand-slam-preview-rows` | 0/21 | 1 | bez Fast CI | fix(atp): pin Grand Slam preview and confirmation to the same Saved head |
| #2071 | `7f97234a4` | `feat/atp-earth-grand-slam-import-calendar-review` | 0/47 | 0 | bez Fast CI | feat(atp): show Grand Slam dates and W52 windows before import |
| #2070 | `0065c8976` | `feat/native-fork-saved-player-roster-20261211` | 21/159 | 0 | jiné selhání | Show Saved native ranking and finals in player profiles |
| #2067 | `365e86826` | `feat/atp-earth-grand-slam-admin-import` | 13/97 | 0 | bez Fast CI | feat(atp): reject incompatible Grand Slam windows before staging |
| #2066 | `719192e82` | `feat/atp-earth-grand-slam-saved-week-preview` | 1/195 | 0 | bez Fast CI | feat(atp): import and Save the Grand Slam source in Admin |
| #2064 | `3cc1848fe` | `test/atp-earth-best14-w52-rollover` | 3/106 | 1 | jiné selhání | test(atp): verify Best 14 expiry through W01 1992 |
| #2063 | `2d808469d` | `feat/historical-saved-player-attributes-20261211` | 5/695 | 3 | bez Fast CI | Review and stage player attribute changes in Admin |
| #2062 | `d72e625e7` | `buuk` | 0/229 | 1 | bez Fast CI | Allow a reviewed attribute Set on a native Run fork |
| #2061 | `bc57ad89f` | `buuk` | 1/313 | 0 | bez Fast CI | Experiment with canonical Footwork on match returns |
| #2060 | `41da40f93` | `feat/saved-player-attributes-admin-20261211` | 4/319 | 0 | bez Fast CI | Show historical Saved attributes in the Admin player profile |
| #2059 | `c3ec2828c` | `test/atp-earth-best14-native-policy` | 0/94 | 0 | jiné selhání | test(atp): verify Best 14 across the 1990 W52 season boundary |
| #2058 | `a57380a0c` | `buuk` | 8/354 | 0 | bez Fast CI | Show saved sporting attributes in the Admin player profile |
| #2055 | `54f9bbc1b` | `buuk` | 82/20282 | 2 | jiné selhání | feat(admin): compare Run archives, confirm copies and recover Saved history |
| #2054 | `de1e630a6` | `test/atp-earth-best14-native-policy` | 11/89 | 0 | jiné selhání | Review explicit Best 14 in ATP Earth Tour Admin |
| #2052 | `4a64138d4` | `buuk` | 0/56 | 0 | bez Fast CI | Verify an explicit Best 14 policy on a 1990 ATP Earth W52 Run |
| #2051 | `1d3c2d89e` | `buuk` | 16/924 | 1 | jiné selhání | Show Saved history differences for same-Run archive collisions |
| #2050 | `41760010b` | `test/atp-earth-1990-w52-reference-setup` | 16/222 | 0 | jiné selhání | Show Saved Grand Slam W52 windows in ATP Earth Admin |
| #2045 | `8791c5491` | `buuk` | 0/216 | 0 | jiné selhání | Verify the 1990 ATP Earth W52 reference setup over real HTTP and SQLite |
| #1894 | `09255b767` | `buuk` | 55/1105 | 7 | červené | feat(atp): Dallas 2025 playable on a native W52 Run (Q W05 → Main W06 → Official points) |
| #1877 | `6da569c54` | `buuk` | 14/360 | 1 | jiné selhání | Guide new ATP Runs through W52 package setup |

## T · testy Suite 2.2 mimo kandidáta (18)

| PR | SHA | Základna | Obsaženo | Konflikty | CI | Název |
| --- | --- | --- | --- | --- | --- | --- |
| #2242 | `90cbd01e1` | `buuk` | bez kódu | 0 | jiné selhání | Test Suite 2.2 · Závěrečné předání, audit 20 návrhů a důkazy bez integrace |
| #2241 | `d2150dc24` | `buuk` | 13/145 | 0 | bez Fast CI | Test Suite 2.2 · Recover four legacy slot contracts with real owned Draw and Health |
| #2240 | `a5f3e2d69` | `buuk` | 36/688 | 0 | bez Fast CI | Bind hybrid operator approval to the original task, receipts and terminal history |
| #2239 | `843939cf5` | `buuk` | 107/1264 | 0 | bez Fast CI | Test Suite 2.2 · Verify W80 restart history, WAL and individual Cup awards |
| #2236 | `e7bf1d564` | `buuk` | 2/161 | 0 | bez Fast CI | Test Suite 2.2 · Restore real API lifespan and worker shutdown coverage |
| #2231 | `72f0c0e3b` | `buuk` | 13/1341 | 0 | bez Fast CI | Test Suite 2.2 / Seal W52 and W6 fixture copies and share immutable checkpoint text |
| #2228 | `959410315` | `buuk` | 12/98 | 1 | bez Fast CI | Test Suite 2.2 · Restore Admin diagnostics launcher checks and isolate Run storage |
| #2227 | `122041197` | `buuk` | 4/688 | 5 | bez Fast CI | Test Suite 2.2 – Verify read-only Viewer actions, source dependencies and GET requests |
| #2226 | `3fa3cd8ce` | `buuk` | 1/107 | 0 | bez Fast CI | Test Suite 2.2 – Check Saved roster context through profile and return links |
| #2225 | `82fc29ce2` | `buuk` | 21/558 | 0 | bez Fast CI | Test Suite 2.2 – Keep independent Save reads and verify archive, Restore and restart evidence |
| #2224 | `b6881bac5` | `buuk` | 1/122 | 1 | jiné selhání | [Suite 2.2] Cover shared Admin browser helpers and verify the existing launch commands |
| #2222 | `b70adf19a` | `buuk` | 128/727 | 2 | bez Fast CI | [Suite 2.2] Check Saved Viewer routes, legacy reads and Home timing independently |
| #2221 | `45ad9567d` | `buuk` | 0/903 | 0 | bez Fast CI | Test Suite 2.2 · Pair a real Saved v2 W6 rollover, Restore and replay with Gen II L5 |
| #2217 | `fd2062faa` | `buuk` | 0/2291 | 0 | bez Fast CI | Test Suite 2.2 · Inventory engine generations, legacy contracts, dependencies and actual CI overlap |
| #2216 | `f686d5bdd` | `buuk` | 6/1290 | 2 | bez Fast CI | Test Suite 2.2 · Recover missed Earth checks and place critical modules from complete telemetry |
| #2193 | `4acf9c70b` | `buuk` | 3/55 | 0 | bez Fast CI | Test Suite 2.2 / Reuse the checked post-Save response in wide-season acceptance |
| #2190 | `3bb106e5b` | `buuk` | 5/77 | 2 | bez Fast CI | Test Suite 2.1 / Reuse verified W2 input across two independent knockout suites |
| #2157 | `b30aa9f9a` | `buuk` | 2/6 | 0 | bez Fast CI | Reuse the verified position read in the slow Earth fork acceptance |

## P · měření nebo důkaz, neintegrovat (3)

| PR | SHA | Základna | Obsaženo | Konflikty | CI | Název |
| --- | --- | --- | --- | --- | --- | --- |
| #2375 | `004e4e7ac` | `work/gen2-runner-calibration-20261222` | 0/672 | 0 | červené | [EXPERIMENT · HOLD · DO NOT MERGE] Gen II live MatchEngine workers and early FAX A/B/B/A (#2370) |
| #2372 | `f1766dac9` | `work/gen2-terminal-cache-restore-20261222` | 0/360 | 0 | zelené | Gen II HOLD — gated same-runner full FAX S0/S1 A/B/C cumulative performance proof |
| #2368 | `2693f9f99` | `work/gen2-runner-calibration-20261222` | 33/206 | 0 | zelené | EXPERIMENT — compose native-week canonical records with compiled writer in S0 — DO NOT MERGE |

## E · nahrazený experiment nebo diagnostika, archivovat (85)

| PR | SHA | Základna | Obsaženo | Konflikty | CI | Název |
| --- | --- | --- | --- | --- | --- | --- |
| #2366 | `38bb5c6d3` | `work/gen2-runner-calibration-20261222` | 0/188 | 0 | zelené | EXPERIMENT — early FAX Entry, Draw and Transition phase profile — DO NOT MERGE |
| #2341 | `a6441a8de` | `work/gen2-slot-canonical-field-blocks-20261220` | 0/241 | 0 | zelené | Gen II: measure current compiled native slot costs without double counting |
| #2331 | `edb67fb42` | `work/gen2-cold-open-receipt-batch-20261220` | 0/159 | 0 | červené | Gen II: exclusive slot wall/CPU profiling for performance prioritization |
| #2184 | `5c8df0689` | `work/gen2-hybrid-abi-phase3-20261213` | 1/426 | 1 | bez Fast CI | Gen II · volitelný MatchEngine sampler E se stávajícími seedy Pythonu |
| #2176 | `3e626dc58` | `work/phase2-history-closed-editions-20261213` | 1/451 | 3 | bez Fast CI | [Experiment] Reopen a replay-verified Gen II Edition projection under a separate local key |
| #2175 | `5e719817e` | `work/gen2-hybrid-abi-phase3-20261213` | 0/317 | 0 | bez Fast CI | [EXPERIMENT · DO NOT MERGE] Gen II · batch seven independent single draws per rally segment |
| #2165 | `e991daf5e` | `work/gen2-command-result-bytes-20261213` | 11/50 | 8 | bez Fast CI | Gen II experiment · reuse verified match results in sequential slots without workers |
| #2164 | `dc57b09b2` | `work/gen2-integrated-d-20261213` | 128/199 | 8 | bez Fast CI | Gen II: reuse verified match-result bytes within one slot command |
| #2162 | `6eb0974e4` | `buuk` | 0/210 | 0 | bez Fast CI | [DIAGNOSTIC — DO NOT MERGE] Gen II · FAX W5/W7 compatibility and exact worker comparison |
| #2159 | `ec7732f5d` | `buuk` | 72/415 | 7 | jiné selhání | Gen II-L5: isolate slot ranking validation and compact match workers |
| #2144 | `ce452f9a6` | `experiment/gen2-fax-provisional-retractions-20261212` | 0/452 | 14 | bez Fast CI | [EXPERIMENT — DO NOT MERGE] Gen II-L5 · FAX · postup z kvalifikace při odhlášení před losem |
| #2143 | `d384e65d1` | `experiment/gen2-fax-simultaneous-decisions-20261212` | 0/331 | 14 | bez Fast CI | [EXPERIMENT — DO NOT MERGE] Gen II-L5 · FAX · stažení předběžné přihlášky před uzávěrkou Main |
| #2142 | `027f9b990` | `experiment/gen2-fax-w20-open-20261212` | 8/741 | 14 | bez Fast CI | EXPERIMENT — DO NOT MERGE / Gen II-L5 FAX • otevření W20 ve sdíleném procesu |
| #2141 | `23164730d` | `experiment/gen2-fax-published-results-20261212` | 0/144 | 14 | bez Fast CI | [EXPERIMENT — DO NOT MERGE] Gen II-L5 · společná kontrola obnovy W19, rychlého otevření a výpisu W21 |
| #2140 | `edc3d480f` | `experiment/gen2-fax-ranking-chain-20261212` | 0/416 | 14 | bez Fast CI | [EXPERIMENT — DO NOT MERGE] Gen II-L5 · FAX · souběžné přihlášky, uzávěrka, WC a losy z jednoho stavu |
| #2139 | `2035ec678` | `experiment/gen2-fax-w21-continuation-20261212` | 0/453 | 14 | bez Fast CI | EXPERIMENT — DO NOT MERGE / Gen II-L5 FAX • rychlejší otevření rozehrané W20 |
| #2138 | `a4f507cea` | `experiment/gen2-saved-season-results-20261212` | 0/187 | 14 | bez Fast CI | [EXPERIMENT — DO NOT MERGE] Gen II-L5 · FAX · průběžné výsledky bez zásahu do vývoje hráčů |
| #2137 | `303ac65eb` | `experiment/gen2-fax-w21-continuation-20261212` | 0/480 | 14 | bez Fast CI | [EXPERIMENT — DO NOT MERGE] Gen II-L5 · FAX · sedm uzávěrek podle aktuálního pořadí a přechod sezony |
| #2136 | `472c7ce32` | `experiment/gen2-fax-v4-adoption-20261212` | 0/632 | 14 | bez Fast CI | EXPERIMENT — DO NOT MERGE / Gen II-L5 FAX 026/027 od závazné W14 po publikaci W21 |
| #2135 | `dda039e5c` | `experiment/gen2-season-archive-endurance-20261212` | 1/136 | 14 | bez Fast CI | [EXPERIMENT — DO NOT MERGE] Gen II-L5 · dávkové čtení historie K-27 po 5 až 25 sezonách |
| #2134 | `db96d0b01` | `experiment/gen2-fax-season-closing-20261212` | 0/222 | 14 | bez Fast CI | [EXPERIMENT — DO NOT MERGE] Gen II-L5 · kontrola dopadu archivu na jednotlivé výměny FAX |
| #2133 | `bf0cc6917` | `experiment/gen2-fax-season-closing-20261212` | 4/549 | 14 | jiné selhání | [EXPERIMENT — DO NOT MERGE] Gen II-L5 · výsledky, tituly a hráčské bilance v archivu sezon |
| #2132 | `3e7492e6d` | `experiment/gen2-fax-season-closing-20261212` | 0/214 | 14 | červené | [EXPERIMENT — DO NOT MERGE] Gen II-L5 · kontrola 25 přechodů sezon a uložené historie |
| #2131 | `cfb672c7a` | `experiment/gen2-fax-saved-rankings-20261212` | 1/563 | 14 | bez Fast CI | [EXPERIMENT — DO NOT MERGE] Gen II-L5 · archiv pořadí při změně pravidel mezi sezonami |
| #2130 | `92e9e357c` | `experiment/gen2-fax-ranking-entry-20261212` | 8/1624 | 14 | bez Fast CI | EXPERIMENT — DO NOT MERGE / Gen II-L5 FAX • W12 Saved v4 adoption after migration |
| #2129 | `512f0f0da` | `experiment/gen2-fax-ranking-entry-20261212` | 0/591 | 14 | bez Fast CI | [EXPERIMENT — DO NOT MERGE] Gen II-L5 · uložené žebříčky FAX a přechod W61 do další sezony |
| #2127 | `b03fff5f7` | `experiment/gen2-slot-ranking-compact-20261212` | 0/557 | 14 | bez Fast CI | [EXPERIMENT — DO NOT MERGE] Gen II-L5 · živý žebříček, přeplněné přihlášky a losy FAX |
| #2119 | `948308775` | `experiment/gen2-restart-decode-20261212` | 0/345 | 14 | bez Fast CI | [EXPERIMENT — DO NOT MERGE] Gen II‑L5 · ověřování otisků rankingu při restartu G/H |
| #2117 | `37dc038ad` | `codex/fax-005-007-native` | 7/515 | 53 | jiné selhání | Measure and reduce native FAX W4–W6 verification cost on the current engine |
| #2114 | `6d621b560` | `experiment/gen2-slot-ranking-compact-20261212` | 3/462 | 14 | bez Fast CI | [EXPERIMENT — DO NOT MERGE] Gen II‑L5 · dekódování checkpointu při restartu |
| #2106 | `ba30c99a9` | `experiment/gen2-slot-ranking-compact-20261212` | 0/598 | 14 | jiné selhání | [EXPERIMENT — DO NOT MERGE] Gen II‑L5 · průběžné dekódování výsledků workerů |
| #2096 | `77ea3b7d5` | `experiment/gen2-l5-slot-snapshot-20261212` | 14/701 | 14 | jiné selhání | [EXPERIMENT — DO NOT MERGE] Gen II‑L5 · lokální dekodér rankingu a kompaktní vstupy workerů |
| #2092 | `649b5a5dc` | `experiment/gen2-k27-lifecycle-health-20261211` | 6/417 | 10 | jiné selhání | [EXPERIMENT — DO NOT MERGE] Gen II‑L5 · opakovaná validace rankingu v hustém slotu |
| #2088 | `ba230a364` | `experiment/gen2-runtime-ledger-20261206` | 355/1181 | 10 | jiné selhání | [EXPERIMENT — DO NOT MERGE] Gen II-L5 K-27: segmentace historie Lifecycle a Health |
| #2082 | `349324709` | `experiment/gen2-runtime-ledger-20261206` | 0/180 | 9 | červené | [EXPERIMENT — DO NOT MERGE] Stream the Gen II-L5 ranking input hash |
| #2077 | `9b4ed4adc` | `fix/w16-inspect-checkpoint-read-compatibility-20261211` | 6/38 | 0 | bez Fast CI | W16 – omezit opakované plnění cache klíčů při replayi Saved HEAD |
| #2072 | `322c11e50` | `codex/w16-cold-saved-history` | 0/12 | 0 | bez Fast CI | Preserve ordinary checkpoint reads in the W16 Inspect candidate |
| #2069 | `98a359d2d` | `buuk` | 23/198 | 0 | červené | W16: souběžné ověření otisků Saved historie při prvním Inspectu |
| #2057 | `4864a72b9` | `buuk` | 4/126 | 0 | červené | Prototyp: ověřený Saved prefix pro Inspect změněného checkpointu v13 |
| #2046 | `571052e6c` | `experiment/gen2-runtime-ledger-20261206` | 0/163 | 10 | bez Fast CI | [EXPERIMENT — DO NOT MERGE] Slimmer Gen II match-worker input |
| #2033 | `5b3e538de` | `claude/keen-planck-hkcdtk` | 27/129 | 2 | červené | [DIAGNOSTIC · measured null · DO NOT MERGE] Combined-engine profile after #2013–#2025; value-hash memo candidate |
| #2031 | `02d8173b9` | `buuk` | 4173/9711 | 9 | jiné selhání | [EXPERIMENT — DO NOT MERGE] Gen II-L…L5: authenticated ledger runtime, segmented Tour authority, bounded simulation |
| #2021 | `8c2935264` | `buuk` | 70/298 | 4 | bez Fast CI | Derive each exact Save-boundary value once (issue #2017) |
| #1992 | `3600db673` | `experiment/speed-architecture-20261203-baseline` | bez kódu | 0 | bez Fast CI | [EXPERIMENT · DO NOT MERGE] New deterministic simulation core |
| #1991 | `5df7a29eb` | `experiment/speed-architecture-20261203-baseline` | 2/1819 | 1 | jiné selhání | [EXPERIMENT · DO NOT MERGE] Incremental storage and Cold Inspect |
| #1988 | `5f863a417` | `experiment/engine-speed-20261203-baseline` | 0/1255 | 0 | červené | [EXPERIMENT — DO NOT MERGE] Engine speed 08 — Studené otevření dlouhého Runu |
| #1987 | `45e6f7ac1` | `experiment/engine-speed-20261203-baseline` | 0/840 | 0 | červené | [EXPERIMENT — DO NOT MERGE] Engine speed 07 — Simulace ve větších dávkách |
| #1986 | `0fca8d0c2` | `experiment/engine-speed-20261203-baseline` | 24/1955 | 7 | červené | [EXPERIMENT — DO NOT MERGE] Engine speed 06 — Volný návrh |
| #1985 | `6dc97c7d6` | `experiment/engine-speed-20261203-baseline` | bez kódu | 0 | jiné selhání | [EXPERIMENT — DO NOT MERGE] Engine speed 05 — Volný návrh |
| #1984 | `a528b0fa8` | `experiment/engine-speed-20261203-baseline` | 0/1184 | 0 | jiné selhání | [EXPERIMENT — DO NOT MERGE] Engine speed 04 — Volný návrh |
| #1983 | `e0643c5aa` | `experiment/engine-speed-20261203-baseline` | 10/1695 | 3 | jiné selhání | [EXPERIMENT — DO NOT MERGE] Engine speed 03 — Volný návrh |
| #1982 | `b298715fc` | `experiment/engine-speed-20261203-baseline` | 8/838 | 2 | jiné selhání | [EXPERIMENT — DO NOT MERGE] Engine speed 02 — Volný návrh |
| #1981 | `3422f74e6` | `experiment/engine-speed-20261203-baseline` | 5/1260 | 0 | jiné selhání | [EXPERIMENT — DO NOT MERGE] Engine speed 01 — Volný návrh |
| #1967 | `6dd8032fa` | `diag/tour-inspect-scaling-20261201` | bez kódu | 0 | bez Fast CI | Draft: bounded cold Inspect validation phase handoff (stacked on #1959) |
| #1958 | `4c4cdee39` | `buuk` | 0/209 | 0 | červené | DO NOT MERGE — Nov 30 full cross-platform giant diagnostics with #1957 |
| #1953 | `b933fa9db` | `buuk` | 9/905 | 3 | červené | perf(checkpoint): opt-in přírůstkové (segmentované) ukládání živého checkpointu v13 — prototyp a A/B |
| #1952 | `a5e70a777` | `buuk` | 0/209 | 0 | bez Fast CI | DO NOT MERGE — Nov 29 full 18-cell optimized cross-platform giant diagnostics |
| #1950 | `19cae982b` | `buuk` | 0/962 | 1 | jiné selhání | perf(sqlite): fyzické SQLite/WAL zápisy dlouhého Saved v2 Runu — měření a secure_delete=FAST |
| #1944 | `6e3dca6c2` | `claude/epic-shannon-zx6y13` | 0/509 | 2 | bez Fast CI | Worker pool: druhý timeout a zaseknutý preflight z #1936 (oprava pro #1909) |
| #1942 | `ee32fd7f8` | `buuk` | 0/209 | 0 | jiné selhání | test: cross-platform giant matrix (Windows x64, Linux x64 and ARM64) |
| #1920 | `18bf7156c` | `buuk` | 9/849 | 1 | jiné selhání | Draft #1917: cheaper child RNG, byte-identical results (−2.9 % instructions per ko64, −3.6 % on top of #1916) |
| #1909 | `b5e1ab34f` | `buuk` | 86/2175 | 2 | bez Fast CI | Opt-in spawn workers for independent frozen slot matches + one-hash-per-match effects |
| #1907 | `1372c3184` | `buuk` | 76/854 | 0 | červené | perf(save): manual Tour Save transfers the live checkpoint decode only when exclusive |
| #1895 | `45893e52d` | `buuk` | 25/97 | 1 | červené | diag(perf): shared-slot week A/B at two history depths; two duplicate-work candidates measured null |
| #1875 | `47beee7a2` | `buuk` | 41/439 | 1 | bez Fast CI | perf(saved): share verified dependency graphs across historical revisions |
| #1837 | `a18f8daa8` | `buuk` | 33/177 | 2 | bez Fast CI | perf(saved): keep the oversize live checkpoint decode resident |
| #1835 | `51dbde899` | `buuk` | 0/604 | 0 | červené | test(load): one-shot 1000-player five-season Saved v2 run after merged #1834 |
| #1833 | `c6df6e13d` | `buuk` | 4/18 | 1 | bez Fast CI | perf(saved): defer canonical checks during dependency routing |
| #1832 | `27b9f5a05` | `buuk` | 0/95 | 1 | bez Fast CI | perf(json): avoid double decoding large Health and Tour states |
| #1831 | `7e2baabd8` | `buuk` | 2/72 | 1 | bez Fast CI | perf(lifecycle): avoid full JSON decode merely to select lifecycle schema |
| #1830 | `d57c91fd2` | `buuk` | 17/71 | 0 | bez Fast CI | experiment(saved-v2): bound transient flattening allocations on wide DAG reads |
| #1829 | `e524ccb67` | `buuk` | 6/174 | 1 | bez Fast CI | perf(tour): deduplicate cold inspection readiness and match slot scans |
| #1828 | `dd0cc2fcc` | `buuk` | 0/832 | 0 | jiné selhání | test(load): real 1000-player Saved v2 W9 checkpoint, Save telemetry and no-auto-five-season guard |
| #1825 | `bce30e34c` | `buuk` | 0/427 | 1 | jiné selhání | perf experiment: preserve signed Global Tour isolation with faster exact-type private DTO copies |
| #1824 | `b9960f1c1` | `buuk` | 0/299 | 0 | červené | Diagnostic: genuine native W12 POST Save CPU callgraph with physical integrity and real 24-match replay |
| #1822 | `c68ded8e7` | `buuk` | 0/323 | 0 | jiné selhání | Diagnostic: real W12 native-week HTTP GET/retry overhead vs unavoidable engine operations |
| #1821 | `66d022a01` | `buuk` | 0/769 | 0 | jiné selhání | Prototype: scoped, tamper-evident SQLite sporting-event manifests for W12 Saved history |
| #1820 | `80373ebb9` | `buuk` | 0/551 | 0 | jiné selhání | Draft: 5-year 1000+400-player stress — 300 tournament plan (16–128/Q/World) + real 4/8 baseline |
| #1818 | `6ffacf079` | `buuk` | 0/965 | 0 | červené | Diagnostic: measure real W12 Saved growth + phase-timed next-week manual Save |
| #1817 | `fac6146f7` | `buuk` | 0/105 | 0 | červené | Diagnostic: real 256-player Saved cold read A/B of buuk vs Claude #1803 |
| #1816 | `94936cb07` | `buuk` | 0/153 | 0 | červené | Diagnostic: cProfile real W12/256-player Saved cold inspection from #1815 |
| #1815 | `8ae82c117` | `buuk` | 0/209 | 0 | červené | Diagnostic: 256-player W12 season with eight real Editions and 24 MatchEngine matches |
| #1813 | `b1fee69d4` | `buuk` | 0/74 | 0 | bez Fast CI | Diagnostic only: ATP Earth 1000-player Run vs real ATP Finals match workload |
| #1811 | `ee7d56965` | `claude/merkle-saved-history-prototype` | 0/337 | 0 | jiné selhání | Draft prototype: authenticated append-only Merkle deltas for growing Saved histories |
| #1805 | `4c7271144` | `buuk` | 0/315 | 0 | jiné selhání | Draft: spec + measuring prototype for content-addressed Saved history (37–39× smaller, not wired) |

## R · výzkum tenisových dat, čeká na práva (44)

| PR | SHA | Základna | Obsaženo | Konflikty | CI | Název |
| --- | --- | --- | --- | --- | --- | --- |
| #2030 | `5a900db2c` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Historical ATP season rules 2015–2026 (research only) |
| #2029 | `dd7575120` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | docs(tennis): research ATP Challenger circuit 1990–2026 |
| #2028 | `681c0d060` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Research ATP season rules 1990–2002 |
| #2027 | `1f5da5227` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Research historical ATP season rules 2003–2014 |
| #2026 | `1d70cca2b` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Research ITF, junior, team and other historical tennis circuits |
| #2012 | `e92c35398` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | docs(tennis): historical research — season 1990 |
| #2011 | `35e1610c4` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | docs(tennis): historical tournament research — 1991 season |
| #2010 | `a669af280` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Historical tennis research — 1993 season |
| #2009 | `2ca761b1f` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Historical tennis research: 1992 season |
| #2008 | `be21852ba` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | docs(tennis): historical tournament research — 1994 |
| #2007 | `58cb9e727` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Research: historical tennis season 2002 (#1919) |
| #2003 | `902d0aff7` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Historical tennis research: 1997 season |
| #2002 | `5ba432453` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Historical tennis research: 1998 season (PR #1919) |
| #2001 | `c36379a9d` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Data: historical tennis research — 1995 season |
| #2000 | `f6ce6d860` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Research ATP historical tournament editions — 1999 (#1919) |
| #1999 | `6136af525` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | docs(tennis): historical tournament research — 1996 |
| #1998 | `f56c1dad8` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Research ATP historical editions — 2000 |
| #1997 | `a3451f35f` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Historical tennis research: 2001 season (#1919) |
| #1996 | `14cd6071d` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Research historical ATP tournament editions — 2006 |
| #1995 | `e2d327f00` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | docs(tennis): historical tournament research — 2003 |
| #1994 | `5900bb7f5` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | [Draft] Historical tennis research — 2005 season |
| #1993 | `bd526b5a7` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Historical tennis research — 2004 season (#1919) |
| #1978 | `ef0248c80` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | data(tennis): historical tournament research 2007 |
| #1977 | `45be11d0d` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | data(tennis): historical research — 2008 season |
| #1976 | `69a7e2802` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | docs(tennis): historical research — ATP season 2009 |
| #1975 | `9fe02d830` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | [Research] Historical ATP season 2011 |
| #1974 | `a80c53ea6` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | docs(tennis): historical tournament research — 2010 |
| #1973 | `5e0976121` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Historical tennis research — 2013 season |
| #1972 | `3a1393bb0` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | [Research] Historical ATP and Grand Slam editions — 2012 |
| #1971 | `93027ce7e` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Research historical tennis tournaments — 2014 |
| #1969 | `8dee98ddd` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | [Research] Historical ATP and Grand Slam editions — 2016 |
| #1968 | `2fc98f29d` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | [Research] Historical ATP tournament profiles — 2015 |
| #1966 | `2cd28e4cd` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Draft: Historical tennis research — 2019 season (#1919) |
| #1965 | `dc39fe675` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | docs(tennis): historical tournament research — 2017 |
| #1964 | `dbf9c045c` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | [Research] ATP historical tournament profiles — 2018 |
| #1963 | `bab814eec` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Draft: historical tennis research — 2020 season |
| #1962 | `8b6f55cfb` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | docs(tennis): historical tournament research — 2021 season |
| #1961 | `9597949e3` | `data/real-tennis-tournament-register` | bez kódu | 0 | bez Fast CI | Draft: historical tennis research — 2022 season (#1919) |
| #1919 | `c1e8a67fd` | `buuk` | bez kódu | 0 | jiné selhání | Historical ATP & Grand Slam tournament register — real-world evidence (1990–2026) |
| #1906 | `c11685784` | `buuk` | 0/913 | 0 | jiné selhání | ATP 2019 batch 01: pinned inventory, historical evidence and Q/Main blockers |
| #1904 | `82325457c` | `buuk` | 0/691 | 0 | jiné selhání | ATP 1991–2019: phase evidence for 1,943 occurrences and per-year inventory |
| #1903 | `4174cc999` | `buuk` | bez kódu | 0 | bez Fast CI | Grand Slams: independent 1990–2026 evidence and first W52 import candidate |
| #1898 | `50824dd4c` | `buuk` | 0/1895 | 0 | jiné selhání | ATP W52: phase calendar evidence from 2025 backward |
| #1891 | `e9a90f3ed` | `buuk` | 0/2612 | 0 | bez Fast CI | ATP 1990 batch 01: chronological inventory and January historical evidence |

## O · dokumentace a rozhodnutí vlastníka (11)

| PR | SHA | Základna | Obsaženo | Konflikty | CI | Název |
| --- | --- | --- | --- | --- | --- | --- |
| #2258 | `53814bb3d` | `buuk` | bez kódu | 0 | jiné selhání | Phase 9 · Gen II package readiness and pre-alpha acceptance matrix |
| #2256 | `a0f19c7ee` | `buuk` | bez kódu | 1 | bez Fast CI | Phase 9 · consolidate project leadership, Gen II evidence and pre-alpha gates |
| #2252 | `bf956f71f` | `buuk` | bez kódu | 0 | bez Fast CI | Docs: License & Intellectual Property baseline — proprietary strategy (draft) |
| #2233 | `e0c4993e4` | `buuk` | bez kódu | 0 | bez Fast CI | Gen II · Phase 8 / Společná sezona, dvě selhání ve W61 a výsledky následných kontrol |
| #2191 | `81548c45d` | `buuk` | bez kódu | 0 | bez Fast CI | Gen II · technologická roadmapa, druhá sezona FAX a soukromé úložiště |
| #2188 | `3760fee5a` | `buuk` | bez kódu | 0 | bez Fast CI | Master v91 — collection of open product and development directions |
| #2177 | `038348c85` | `buuk` | bez kódu | 0 | bez Fast CI | Gen II · předání fází 3–7, Admin, FAX, archiv kariér a Test Suite 2.2 |
| #2056 | `cdfdd9cb4` | `buuk` | bez kódu | 0 | bez Fast CI | [OWNER-ONLY · DO NOT MERGE/CLOSE] FAX svět a balíčky — Radimův návrhový prostor |
| #2044 | `8b4f520bf` | `buuk` | bez kódu | 0 | bez Fast CI | docs(atp): record W52 acceptance evidence and the first historical blocker |
| #1823 | `7bd900736` | `buuk` | bez kódu | 0 | bez Fast CI | ADR for Work: approve one authenticated Saved v2 Merkle architecture before production |
| #1765 | `409cdbc44` | `buuk` | bez kódu | 3 | bez Fast CI | Master v87: separate Turn Pro event before first Tour entry |

