# §22 · Predikce (dílčí audit)
[Osnova](chapter_index.md) · [Metodika](README.md) · [§2](chapter_02.md) · [§5](chapter_05.md) · [§17](chapter_17.md)

23.12.2026 · B fa4cd02dc5227768f75b3d12d3501a40ded30a68, C ae7f73098186bfb709db4db2ce9c1b5c27e51ef3. Výřez M4074–4241 (§22.1–11), §22.12–16 zbývá. 108 ID, 92 účinných (posouditelné směry, nikoli povinné PA gates), 25 B / 25 C posouzených. **M4076 a 31.22 M6119 výslovně plný Forecast/Future Locks/Forecast Markets/Rare Event odkládají mimo blokující PA.** Pouze §22.2 významové p/α/δ oddělení je rozhodnuto v principu, ne přesná matematika. M22.10 Conflict Fork a M22.11 Scenario Direction jen běžný směr. Nepovyšovat navrženou matematiku ani pravděpodobnostní produkt na závaznou současnou implementaci. Nezaměnit Match Reconstruction, Player AI estimation, Match/Tournament Lab či sport RNG s Forecast. 

## Evidence

- L · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/match_test_lab_service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/match_test_lab_service.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/match_lab_paired_comparison.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/match_lab_paired_comparison.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/tournament_test_lab_service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/tournament_test_lab_service.py), §3 evidence V25–33. Match Lab scenario immutable portable source/copy context incl internal player fields, seed + optional distinct batch_seeds max100. Actual shared MatchEngine simulate per seed, result fingerprints, winner/sets/rallies/time, diagnostics seed_count/wins/distinct results/retirements/averages, explicit isolated/run_mutation_performed=False/live_link=False. Session can pin exact fingerprint, import from supported Saved source, replay same seed; production kernel version and warnings. Paired comparison max12 exact signed64 seeds, baseline vs candidate pinned scenario, winner flip/deltas and result hash; explicitly **common initial RNG state is not guarantee identical RNG consumption after structural divergence**, source_equivalence_proven=False. Existing tests/api/test_match_lab_paired_comparison_api.py and tests/application/test_match_lab_paired_comparison.py inspected, not rerun. No automatic confidence bound/primary metric stopping/Forecast session continuation/large scenario archive. Limits apply lab tools, not arbitrary future Forecast cap violation. Empirical count not certainty. Lab not source-current real sporting truth without independent validation. Portable scenario may be edited, no source Run mutation. Actual match kernel stores per-rally probability internally (§16/17) but neither rally chance nor raw win counts are complete calibrated Absolute/Public match probability.
- TAL · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_prospect_materialization_service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_prospect_materialization_service.py) blob 034c769eaf83f9a6a7b060b16d0f7c59f6dc2d33 B=C. Legacy cohort materialization generates cohort_forecast before generation from review_fingerprint, Run/world, season, annual/weekly targets, frozen rarity policy and expected country band counts; embeds forecast in each record. Report compares materialized_count/actual bands vs expected (n×weights), frozen fingerprint, rejects inconsistent forecast copies across records. Legacy conditional fallback explicitly labelled legacy_conditional_materialized_count, expectation count from known materialized count, not independent prediction. This improves §5 evidence beyond WorldTalentPreviewService (A in §5); **native_calendar_cohort_service does not serialize cohort_forecast**, so no claim all native cohort expectation vs actual lifecycle solved. Revised §5 existing MA-05-0072–77 evidence link without new IDs/status changes. The birth-year allocation T05-1 fairness defect remains. 
- R · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/authoritative_run_simulation_driver.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_run_simulation_driver.py), §17 T17-3. Match Reconstruction is bounded deterministic search of exact current eligible match under frozen pre-slot source, preview fingerprints include attempt count + candidate results, warning when requested candidates not filled. Warning explicitly says forcing, nearest-match and probability estimates unsupported. Chosen candidate may be adopted via confirmed sporting command; not a conditional Forecast, never evidence of general forced result. T17-3 constraint validation accepts contradictory collection (e.g. winner and losing game count) and actual filter rejects impossible, missing duration/form constraints; future locks cannot bypass current valid draw/entry geometry. M4197/4199 partial overlap, not promise global lock.
- F · Full Forecast/Markets/Future Lock/candidate materialization pipeline not identified in B/C src named forecast/future_lock/absolute_prediction; references mainly Talent Intake/entry probability/tests/reconstruction and actual native Fork support §7. Search plus visible lab/request/command scopes insufficient to conclude every proposed subsystem definitively absent. Status U for unverified future capabilities as desired, not pre-alpha failures. Real user-copy Fork or historical lab import not a Forecast sample. Shared semantic storage/replay §24/25. Existing command runner actual match reconstruct preview does not store many continuable Branch worlds; don't conflate explicit isolated scenario with fully general arbitrary future.
- V · §2 Viewer informational boundary/PAQ111 (no hidden Absolute future for AI), §13 as-of disclosure issues, §21 source history. No complete public probability producer, odds market or surprise metric validated; do not expose internal lab player data as public prediction, no future-leak claim without actual public endpoint. p/δ/α contract in M4091–97 is semantic distinction, formula and calibrations open. A direction-induced or locked scenario is qualitatively different conditional model, not fair natural probability. Hypothetical simulated bookmaker/markets here are project design not real-world wagering actions. 

## PROPOSAL-22-001 · Doporučení (není nové rozhodnutí)

Neprogramovat plný Forecast/Future Locks před akceptací běžně hratelných FAX/ATP, deterministic Save/Restore/Replay a validity. Match/Tournament Labs a jejich paired comparisons jsou již užitečné pro kontrolovanou kalibraci; rozšiřovat až podle skutečné otázky a opraveného sport modelu. Později small immutable forecast scope: authenticated source/content fingerprint, versioned RNG stream, samples/counts + uncertainty, explicit Absolute vs Public visibility; natural sampling, no forced samples mixed. Opravdová conditional simulation a materialization dát za explicitní review a test rule compatibility. Větší počet vzorků nikdy nevyřeší biased development/předčasně chybějící talent, nesprávnou eligibility nebo points. Preferuji průběžnou agregaci a reproducible IDs před ukládáním všech worlds. No change to sport model or approved rules.

## Ledger §22.1–11

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-22-0001 | 4082 | Silný směr Absolute Prediction interní skutečný/skrytý stav snapshotu. | PARTIAL | PARTIAL | L | NOT YET AUDITED |
| MA-22-0002 | 4083 | Silný směr Viewer Prediction pouze tehdy oprávněně známá data. | NOT YET AUDITED | NOT YET AUDITED | V | NOT YET AUDITED |
| MA-22-0003 | 4085 | Absolute jako modelová podmíněná pravděpodobnost, nikoli neomylná realita. | PARTIAL | PARTIAL | L | NOT YET AUDITED |
| MA-22-0004 | 4085 | Počet vzorků zlepšuje statistickou nejistotu, ne correctness kalibrace. | NOT YET AUDITED | NOT YET AUDITED | L | NOT YET AUDITED |
| MA-22-0005 | 4087 | Predikce jasně označená odděleně od skutečného výsledku. | PARTIAL | PARTIAL | L | NOT YET AUDITED |
| MA-22-0006 | 4087 | Veřejný výstup nesmí odhalit skrytou formu/zdraví/atributy/talenty. | NOT YET AUDITED | NOT YET AUDITED | V | NOT YET AUDITED |
| MA-22-0007 | 4093 | p jako přirozená pravděpodobnost/četnost události. | PARTIAL | PARTIAL | L,TAL | NOT YET AUDITED |
| MA-22-0008 | 4094 | δ směrová vzdálenost od typické oblasti −1..+1. | NOT YET AUDITED | NOT YET AUDITED | V | NOT YET AUDITED |
| MA-22-0009 | 4095 | α velikost bez směru 0..1, není p ani pouhé 1−p. | NOT YET AUDITED | NOT YET AUDITED | V | NOT YET AUDITED |
| MA-22-0010 | 4097 | Referenční distribuce ze simulací, bez předpokladu Gaussu. | PARTIAL | PARTIAL | L | NOT YET AUDITED |
| MA-22-0011 | 4097 | Matematické α/δ, normalizace a robustní odhad otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-22-0012 | 4099 | Stejný odchylkový koncept zápas/turnaj/sezona/země/talent i další. | NOT YET AUDITED | NOT YET AUDITED | V | NOT YET AUDITED |
| MA-22-0013 | 4099 | Více opačných subjektových výkyvů nesmí agregovat falešnou nulu. | NOT YET AUDITED | NOT YET AUDITED | V | NOT YET AUDITED |
| MA-22-0014 | 4101 | Pracovní player-relative znaménko a match surprise konvence (silný směr). | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-22-0015 | 4103 | Referenční distribuce pevně vázaná předudálostním snapshotem. | PARTIAL | PARTIAL | L,TAL | NOT YET AUDITED |
| MA-22-0016 | 4103 | Nula δ/α typická oblast ne nutně jedno exact score; modus odděleně. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-22-0017 | 4105 | Název, definice nuly/vrcholů, agregace, znaménka a symetrie otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-22-0018 | 4109 | Forecast z konkrétního podporovaného Saved bodu, match to Run end. | PARTIAL | PARTIAL | L,F | NOT YET AUDITED |
| MA-22-0019 | 4109 | Každý pokus plně časově platné systémy skrz horizont. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0020 | 4113 | Forecast neprovádí source Run/Branch/time/history mutations. | PARTIAL | PARTIAL | L,F | NOT YET AUDITED |
| MA-22-0021 | 4114 | Žádné sample výsledky, rank, fatigue & players do source skutečné branche. | PARTIAL | PARTIAL | L,F | NOT YET AUDITED |
| MA-22-0022 | 4115 | Forecast neovlivní seed/RNG skutečné budoucnosti. | PARTIAL | PARTIAL | L,F | NOT YET AUDITED |
| MA-22-0023 | 4116 | Forecast samples nejsou automaticky materialized Candidate branches. | PARTIAL | PARTIAL | L,F | NOT YET AUDITED |
| MA-22-0024 | 4117 | Uchovává kompaktní aggregated report + metadata, ne každý svět. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0025 | 4119 | Candidate branches skutečné pokračovatelné alternativní linie, oddělené od samples. | PARTIAL | PARTIAL | F,§7 | NOT YET AUDITED |
| MA-22-0026 | 4121 | Vybraný sample deterministic reconstruction + confirm materialization new branch. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0027 | 4121 | Materializace jednoho sample nemění původní report. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0028 | 4125 | Uživatelský sample count od malého k velmi velkému, ne malé arbitrary product cap. | NOT YET AUDITED | NOT YET AUDITED | L,F | NOT YET AUDITED |
| MA-22-0029 | 4125 | Dopředu čas/zátěž/místo estimate a warning extrémních úloh. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0030 | 4127 | Target Accuracy režim postupně do zadané přesnosti. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0031 | 4127 | Report sample count, uncertainty/confidence interval, convergence, model version. | PARTIAL | PARTIAL | L | NOT YET AUDITED |
| MA-22-0032 | 4127 | Long Forecast Task Center background, bezpečné pause/stop. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0033 | 4129 | Průběžná batch precision a stability více po sobě jdoucích dávek. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0034 | 4129 | Nulové výskyty neprezentovat jako jistých 0%; upper bound/uncertainty. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0035 | 4129 | Přesné batch size, stability tests a prahy otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-22-0036 | 4131 | Stopping kontrolují výslovně primární metriky. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0037 | 4131 | Vzácná vedlejší metrika vlastní count/interval a low precision, ne hold indefinitely. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0038 | 4131 | Názvy a hodnoty sample accuracy profilů otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-22-0039 | 4133 | Stejný model/input/scenario dovolí Add samples bez zahození. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0040 | 4133 | Změna relevantního vstupu nový oddělený report/scenario bez incompatible merge. | PARTIAL | PARTIAL | L | NOT YET AUDITED |
| MA-22-0041 | 4135 | Reopen session po pause/done, Add X Samples jen s dostupnými přesnými vstupy. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0042 | 4135 | Real pilot benchmark odhad času/RAM/workspace. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0043 | 4137 | Absolute Forecast používá časově platný model a rules/detail Runu. | PARTIAL | PARTIAL | L | NOT YET AUDITED |
| MA-22-0044 | 4137 | Bez skrytého zjednodušení; Report Detail jen output agregace, ne sport model. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0045 | 4137 | Fast Estimate samostatně označený. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0046 | 4139 | Samples průběžně agregované; compact report source identity/model/seed/metrics. | PARTIAL | PARTIAL | L,TAL | NOT YET AUDITED |
| MA-22-0047 | 4139 | Report size podle metric cardinality, nikoli sample count. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0048 | 4141 | Temporary RAM/disk estimate; bezpečné uvolnění po stop/finish. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0049 | 4141 | Histogram/convergence limited; no full virtual worlds. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0050 | 4141 | Dostatečné statistiky a continuation/cache/storage policy otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-22-0051 | 4143 | New question in horizon exact stored tags nebo deterministic replay sample IDs. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0052 | 4143 | Prodloužení týchž vzorků z původního horizontu, ne default full endpoints. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0053 | 4145 | Compact vs Reusable storage direction, konkretizace otevřená. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-22-0054 | 4149 | Hypothetical overrides do izolovaných forecastů, ne zdrojové branche. | PARTIAL | PARTIAL | L | NOT YET AUDITED |
| MA-22-0055 | 4149 | Porovnání 2+ scénářů pomocí probabilities a percentage-point differences. | PARTIAL | PARTIAL | L | NOT YET AUDITED |
| MA-22-0056 | 4151 | Report source Run/branch/week, scope, overrides, version/detail, count, uncertainty/time. | PARTIAL | PARTIAL | L,TAL | NOT YET AUDITED |
| MA-22-0057 | 4151 | Datový format, dedup/retence/Compare States vztah otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-22-0058 | 4155 | Forecast Market dlouhá predikční otázka z libovolného podporovaného Saved bodu. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0059 | 4157 | Otázky budoucí #1, Team WC, Finals, titul a vzácný talent (příklady). | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0060 | 4163 | Fair modelová pravděpodobnost a fair odds bez marže, uncertainty. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0061 | 4165 | Absolute Probability ze skutečného interního stavu. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0062 | 4166 | Public Probability z oprávněně známých/odhadovaných informací. | NOT YET AUDITED | NOT YET AUDITED | V | NOT YET AUDITED |
| MA-22-0063 | 4167 | Bookmaker Odds separate model with margin. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0064 | 4168 | Případná simulovaná Market Probability odděleně (později). | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0065 | 4170 | Nemíchat vrstvy a nevystavovat Absolute hráčské AI (viz PAQ111 a §2). | PARTIAL | PARTIAL | V | NOT YET AUDITED |
| MA-22-0066 | 4172 | Historické snapshoty pravděpodobností otázky a multi-candidate graf, event markers. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0067 | 4172 | Resolution100/0 až skutečný stav; historický Viewer pouze tehdy public points. | NOT YET AUDITED | NOT YET AUDITED | V | NOT YET AUDITED |
| MA-22-0068 | 4174 | První ruční výpočet a pozdější auto trigger/week refresh. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0069 | 4174 | Původní snapshot vstup/model beze změny při novější version. | PARTIAL | PARTIAL | L,TAL | NOT YET AUDITED |
| MA-22-0070 | 4176 | Viewer public predikční stránka, Admin overlay vrstev (budoucí). | NOT YET AUDITED | NOT YET AUDITED | V | NOT YET AUDITED |
| MA-22-0071 | 4178 | Vzorce, kalibrace, rare events, confidence, Other/canceled/resolution otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-22-0072 | 4182 | Future Lock jako povinná condition, ne měkký Conditional lock. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0073 | 4186 | Locked Forecast feasibility/probability/forcing preview bez source mutation. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0074 | 4187 | Po ověření skutečná Locked branch sim samostatnou akcí, report immutable. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0075 | 4189 | Minulý lock re-sim od earliest affected point a původní future recoverable. | NOT YET AUDITED | NOT YET AUDITED | F,§7 | NOT YET AUDITED |
| MA-22-0076 | 4189 | Present/future lock effective point či průběžná feasibility kontrola. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0077 | 4191 | Locks/provenance jen Admin, Viewer až skutečně public facts. | NOT YET AUDITED | NOT YET AUDITED | V | NOT YET AUDITED |
| MA-22-0078 | 4191 | Hráčská AI nezískává znalost locked future. | NOT YET AUDITED | NOT YET AUDITED | V | NOT YET AUDITED |
| MA-22-0079 | 4193 | Fulfilled lock přestane omezovat další simulaci, zachová historii. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0080 | 4193 | Edit/delete lifecycle fulfilled/unfulfilled otevřený. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-22-0081 | 4197 | Vynucovat pouze explicit zadanou část a zbytek přirozeně. | PARTIAL | PARTIAL | R | NOT YET AUDITED |
| MA-22-0082 | 4197 | Match winner / score / set scores detail, později broader locks. | PARTIAL | PARTIAL | R | NOT YET AUDITED |
| MA-22-0083 | 4197 | Tournament entry/matchup/round/title; ranking/career/country/intake locks. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0084 | 4199 | Range a aggregate conditions pro lock. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0085 | 4199 | Konfliktní winner vs exact scores validovat. | PARTIAL | PARTIAL | R,§17 | NOT YET AUDITED |
| MA-22-0086 | 4199 | Full field/operator catalog editor otevřený. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-22-0087 | 4205 | Feasibility snapshot Boolean vs compatibility probability across worlds. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0088 | 4206 | Natural Absolute Probability oddělená od lock. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0089 | 4207 | Forcing Cost/Natural Rarity samostatný význam; matematika otevřená. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-22-0090 | 4209 | Pracovní rozklad P(E)=P(C)×P(E∣C), lock řízený compatibility not natural luck. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0091 | 4211 | Feasibility/title funnel plus conditional on entry, health/entry/rank paths. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0092 | 4213 | Locked matchup respektuje actual eligibility/seeding/bracket round (ne náhodný bypass). | PARTIAL | PARTIAL | R,§15 | NOT YET AUDITED |
| MA-22-0093 | 4213 | Lock skutečného match vs pouze kompatibilní potenciální cesta. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0094 | 4215 | Low natural chance ≠ blocker; low feasibility warning, impossible conflict. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0095 | 4219 | Více locků jeden společný order-independent contract. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0096 | 4219 | Joint probability/feasibility a most restrictive lock. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0097 | 4221 | Rare vs difficult vs impossible distinction, severity/source and repair choices; no silent change. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0098 | 4221 | Přesné prahy warning/critical otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-22-0099 | 4223 | Conflict Fork pouze běžný směr, ne silný: dvě candidate branches ze safe point. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0100 | 4225 | Lock Path zachová lock, omit/minimally adjust conflicts (návrh). | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0101 | 4226 | Change Path zachová změnu do bezpečného bodu před porušením lock (návrh). | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0102 | 4228 | Porovnání a zachování jedné/obou/žádné, ne exponential fork explosion. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0103 | 4228 | Trigger/retention/multi-conflict/promotion otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-22-0104 | 4230 | Conflict Fork není materializace všech forecast sample worlds. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0105 | 4234 | Scenario Direction běžný směr, transparentně mění pravděpodobnosti bez guarantees. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0106 | 4236 | Direction nesmí být vydán za přirozený Absolute nezměněného modelu. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0107 | 4238 | Manual rivalry sama budoucnost nesměruje; Direction bez porušení entry/seeding. | NOT YET AUDITED | NOT YET AUDITED | F | NOT YET AUDITED |
| MA-22-0108 | 4240 | Direction period/intensity/allowed systems/composition/relations/name otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
