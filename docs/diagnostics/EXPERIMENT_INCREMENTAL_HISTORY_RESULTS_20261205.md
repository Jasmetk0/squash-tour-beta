# [EXPERIMENT · DO NOT MERGE] Přírůstková historie: výsledky Generace II (5. 12. 2026)

Zadání: PR #1991, komentář 7440617679 (Generace II), protokol v popisu PR a v
`EXPERIMENT_ARCHITECTURE_INCREMENTAL_STORAGE_20261203.md`. Nic z tohoto
dokumentu neschvaluje produktová pravidla ani nemění Master/AGENTS.

## Verdikt (stručně)

- **Úložná vrstva bajtů není úzké hrdlo.** Na skutečném 32hráčovém HTTP/SQLite
  Runu s 57 Saved revizemi stojí celá materializace v2 uzlů ~0,7 s, content
  hash ~0,7 s a kanonické PROOFS ~3,1 s z 21–23 s Cold Inspect. Kvadratický
  růst materializovaných znaků (148 M → 309 M → 1,53 G) je reálný, ale
  absolutně levný. Nový fyzický layout (delta/checkpoint/index) by odstranil
  nejvýš tyto ~4,5 s a nesmí odstranit HEAD replay (~10 s, z toho ~6 s
  MatchEngine), který je povinná autorita.
- **Dominantní opakovaná práce úměrná historii je objektová vrstva:**
  pydantic validace checkpointu (5,2–5,5 s na HEAD) a obranné `deepcopy`
  dekódované historie (Transition 59 %, Save 40 %, Cold Inspect ~14 % času
  pod profilerem). ~83 % payloadu je append-only ledger
  `calendar_player_sporting_checkpoint.state.events`.
- **Kandidát S (strukturální kopie, opt-in) je pozitivní, ale skromný:**
  při hloubce 57 Transition −10 %, Inspect po Save −13 %, warm Inspect −12 %,
  Save −4 %, cold Inspect −2 %; při hloubce 27 převážně v šumu; celý
  produkovaný Run od přípravy (20 Save) −11,4 %; krátká Full Simulation
  (18 revizí) v šumu. Výstupy jsou
  bajtově shodné s A (content hash, fingerprint HEAD, SHA odpovědí, celé DB
  po E2E — viz níže), correctness gate a tamper matice drží verdikt.
- **H1 (sdílení prokázaně neměnných segmentů ledgeru) je negativní** a je
  uzavřena: dnešní doménové modely (MatchResult, MatchContext, Player,
  HiddenCareerTraits — nefrozen, list/dict pole) nejdou dokázat jako neměnné,
  takže se sdílí 2 502 segmentů a 116 333 se odmítne; důkaz stojí víc, než
  ušetří (Transition +18 %, Save +19 %).
- **H1b (pickle round-trip místo deepcopy) je negativní** (0,86–1,18 s vs.
  strukturální 0,68–1,08 s, mikroměření HEAD hloubky 57 s vypnutým GC;
  navíc obchází memo hinty `_copy_decoded_value`, nepřijato).
- **Diagnostická horní mez T** (sdílení bez důkazu, *nikdy kandidát*) ukazuje,
  co by odemkla zmrazená doména: Transition −25 %, Inspect po Save −36 % při
  hloubce 57, s růstem úměrným historii.

Doporučený další krok: zmrazit doménové modely match/historie (tuple místo
list, frozen pydantic, žádné mutovatelné dict pole), aby šlo O(Δ) strukturální
sdílení **dokázat** konstrukcí typu místo běhové kontroly; teprve potom má
smysl měnit fyzický layout. Bez toho alternativní úložiště zrychlí jen
~20 % Cold Inspect.

## Identita a podmínky

| položka | hodnota |
|---|---|
| základ A | `78293936d173d8528a8f41008ae9a191a08d6527` (worktree, `PYTHONPATH=wt-A/src`, cwd = wt-A, bez příznaků) |
| tip experimentální větve před B | `f1f50e0a2749d19ed72ccd14633d58749df893e5` (src strom identický s A, liší se jen docs) |
| B | commity této větve; ramena jen přes env příznaky, výchozí chování = A |
| stroj | 1 cloud kontejner, 4 vCPU, 15 GiB RAM, Linux 6.18, Python 3.13.18, stejný venv pro A i B |
| pokusy | každý pokus nový proces, izolovaná SQLite kopie (backup z read-only vstupu), SHA vstupu před i po |
| GC | výchozí produkční chování (požadavky pozastavují cyklický GC přes `cyclic_gc.py`) |

Ramena (výchozí stav = vypnuto, tedy A):

| rameno | env | význam |
|---|---|---|
| A | – | pinovaný základ |
| S | `BETA_ENGINE_EXPERIMENT_STRUCTURAL_COPY=1` | kandidát: `structural_copy.py` — sémantika deepcopy pro tuple/list/dict/prosté pydantic modely bez generického copy protokolu; vše ostatní (vlastní `__deepcopy__`, enum hinty, neznámé typy) deleguje na `deepcopy` se stejným memo |
| H | `BETA_ENGINE_EXPERIMENT_SHARED_HISTORY=1` | hypotéza H1: sdílet jen prvky tuple polí, které `immutable_history` prokáže jako hluboce neměnné (frozen, bez extra/private, skaláry/enum/tuple/frozenset) |
| T | `BETA_ENGINE_EXPERIMENT_SHARED_HISTORY=trust-diagnostic` | pouze atribuce (horní mez), sdílí bez důkazu; nesmí být kandidát |

Jediný zásah do produkční cesty je volba kopírovací funkce v
`native_fork_source_projection._copy_decoded_value` (obranná kopie dekódované
historie). Úložiště, Saved v2 formát, fingerprinty, PROOFS, replay, lineage
validace i počet Save jsou nezměněné; žádný perzistovaný „verified“ příznak.

## Fixture a W15

- **W15 (`after-W15.sqlite`, SHA `3f443dd3…`) chybí:** artefakt 15245414522
  vrací 404 (expirovaný). Shodná kopie se stejným SHA není k dispozici. Eviduji
  jako **chybějící dlouhý test**. Artefakt W16 (15848348524, SHA `41755a18…`)
  existuje, ale je to jiný vstup a jako W15 nebyl použit.
- Vlastní deterministické fixture (skutečný HTTP `ApiServer`, FAX svět,
  32 hráčů, globální sloty, Saved v2; `ready()` příprava, Next Slot / confirm /
  transition, růstové cykly po 2 edicích každé 2 týdny; **každý krok
  explicitně Saved**; deterministická uuid):

| fixture | příkaz | revize | HEAD logické znaky | DB bajty | build | Save celkem | zmrazené SHA-256 |
|---|---|---|---|---|---|---|---|
| p32c1 | `build --population 32 --weeks 1 --cycles 1` | 27 | 12,3 M | 34 004 992 | 206 s | 87 s (20 Save) | `67665acd706b9058638f680e3a3b3350b3a730aefd508dc037350a490c672142` |
| p32c4 | `build --population 32 --weeks 1 --cycles 4` | 57 | 29,3 M | 83 529 728 | 1 073 s | 477 s (50 Save, 44 % buildu) | `b1d849a14592c35e5b413992608e32dcfa6a69ecb44037dc0b40101161ee5483` |

Fixture byly postaveny na `f1f50e0` (src = A), tedy rameno S je čte jako
**starší Saved v2 vstup**. Po buildu byly převedeny na read-only s prázdným
WAL; dřívější SHA z buildu (`a6fc08ae…`, `3ca795f3…`) předcházejí WAL
checkpointu. Cena jednoho Save rostla lineárně z ~2 s na ~21 s (p32c4).
Databáze ani tokeny nejsou v Gitu.

## Rozklad Cold Inspect (A, p32c4, 57 revizí)

| složka | čas / objem |
|---|---|
| start serveru (`ready`) | 5,0 s |
| cold `GET calendar-tour` celkem | 21,0–22,6 s; odpověď 719 514 B |
| `v2.materialize` | 116 volání, 1,53 G znaků, ~0,69 s |
| content hash (sha256) | ~0,7 s |
| kanonické `PROOFS.prove` | 328 volání, 4,48 G znaků, ~3,1 s |
| `repositories._from_json` | 123 volání, 58,6 M znaků |
| HEAD replay (povinný) | ~10 s, z toho ~6 s MatchEngine |
| obranná kopie odpovědní cesty | ~4,2 s |
| warm `GET calendar-tour` | 3,0–3,2 s |
| `GET saved-revisions` | 0,6–0,7 s |
| peak RSS procesu | ~1,2–1,3 GiB |

Mikroměření HEAD (hloubka 57): materialize 0,26 s, `json.loads` 0,29 s,
sha256 0,05 s, pydantic validace checkpointu 5,2–5,5 s, `deepcopy` 2,1–2,4 s.
Růst mezi fixture: materializované znaky 148 M (19 rev.) → 309 M (27) →
1,53 G (57), PROOFS 404 M → 876 M → 4,48 G — kvadratické, ale s nízkou
konstantou. Co alternativní layout **musí** dál ověřit: každou dosažitelnou
starší revizi (re-hash, content hash, vlastnictví Run/Branch, lineage) —
proto „jen HEAD“ ani odložený audit nejsou přípustné a úspora layoutu je
omezena na bajtovou vrstvu výše.

Profilace podílu `deepcopy` (cProfile, p32c4): Transition 25,8 z 43 s (59 %),
Save 5,4 z 13,7 s (40 %), Cold Inspect ~14 %.

## A/S/S/A — Save a Inspect na zmrazených fixture

Příkaz: `scripts/experiment_ab_matrix.sh $PY wt-A ab1 fx` (pořadí p32c4 save
A,S,S,A → inspect A,S,S,A → p32c1 totéž → T → H; sekvenčně, 1 proces naráz).
`save` = nový proces: cold Inspect → transition preview+execute → draft
Inspect → explicitní `POST save` → Inspect po Save. `inspect` = nový proces:
cold, warm, `saved-revisions`.

Všechny pokusy (wall s, v závorce CPU s procesu ve fázi; identita = content hash/fingerprint HEAD po Save, resp. SHA odpovědí):

| attempt | checkout | flags | phase wall s (cpu s) | peak RSS MiB | input SHA unchanged | output identity |
|---|---|---|---|---|---|---|
| inspect-p32c1-1-A | 78293936d1 | - | calendar-tour:cold: 8.48 (8.35); calendar-tour:warm: 1.35 (1.34); saved-revisions: 0.37 (0.37) | 642 | True | `640e23fe/640e23fe/84c04ec2` |
| inspect-p32c1-2-S | 4a9c402af2 | _STRUCTURAL_COPY=1 | calendar-tour:cold: 8.24 (8.18); calendar-tour:warm: 1.46 (1.44); saved-revisions: 0.47 (0.46) | 644 | True | `640e23fe/640e23fe/84c04ec2` |
| inspect-p32c1-3-S | 4a9c402af2 | _STRUCTURAL_COPY=1 | calendar-tour:cold: 8.88 (8.81); calendar-tour:warm: 1.30 (1.30); saved-revisions: 0.38 (0.37) | 643 | True | `640e23fe/640e23fe/84c04ec2` |
| inspect-p32c1-4-A | 78293936d1 | - | calendar-tour:cold: 7.91 (7.82); calendar-tour:warm: 1.44 (1.42); saved-revisions: 0.40 (0.40) | 644 | True | `640e23fe/640e23fe/84c04ec2` |
| inspect-p32c4-1-A | 78293936d1 | - | calendar-tour:cold: 21.03 (20.90); calendar-tour:warm: 2.97 (2.95); saved-revisions: 0.73 (0.71) | 1235 | True | `5b1fa0ac/5b1fa0ac/d61433f8` |
| inspect-p32c4-2-S | 4a9c402af2 | _STRUCTURAL_COPY=1 | calendar-tour:cold: 20.46 (20.28); calendar-tour:warm: 2.47 (2.47); saved-revisions: 0.62 (0.60) | 1246 | True | `5b1fa0ac/5b1fa0ac/d61433f8` |
| inspect-p32c4-3-S | 4a9c402af2 | _STRUCTURAL_COPY=1 | calendar-tour:cold: 20.69 (20.40); calendar-tour:warm: 2.77 (2.76); saved-revisions: 0.59 (0.58) | 1243 | True | `5b1fa0ac/5b1fa0ac/d61433f8` |
| inspect-p32c4-4-A | 78293936d1 | - | calendar-tour:cold: 21.02 (20.85); calendar-tour:warm: 2.97 (2.96); saved-revisions: 0.58 (0.58) | 1233 | True | `5b1fa0ac/5b1fa0ac/d61433f8` |
| save-p32c1-1-A | 78293936d1 | - | inspect:cold: 8.11 (8.02); transition:preview+execute: 6.56 (6.47); inspect:draft: 2.15 (2.14); save: 3.04 (3.04); inspect:after-save: 1.61 (1.61) | 737 | True | `9237e2432f2c/c5b32ac30191` |
| save-p32c1-2-S | 4a9c402af2 | _STRUCTURAL_COPY=1 | inspect:cold: 7.98 (7.89); transition:preview+execute: 6.46 (6.33); inspect:draft: 2.15 (2.13); save: 2.96 (2.94); inspect:after-save: 1.46 (1.45) | 736 | True | `9237e2432f2c/c5b32ac30191` |
| save-p32c1-3-S | 4a9c402af2 | _STRUCTURAL_COPY=1 | inspect:cold: 8.33 (8.22); transition:preview+execute: 6.69 (6.56); inspect:draft: 2.23 (2.20); save: 3.24 (3.22); inspect:after-save: 1.47 (1.45) | 736 | True | `9237e2432f2c/c5b32ac30191` |
| save-p32c1-4-A | 78293936d1 | - | inspect:cold: 8.42 (8.35); transition:preview+execute: 7.27 (7.16); inspect:draft: 2.65 (2.64); save: 3.36 (3.33); inspect:after-save: 1.83 (1.74) | 738 | True | `9237e2432f2c/c5b32ac30191` |
| save-p32c4-1-A | 78293936d1 | - | inspect:cold: 20.55 (20.46); transition:preview+execute: 16.16 (15.94); inspect:draft: 5.41 (5.39); save: 7.49 (7.44); inspect:after-save: 3.90 (3.87) | 1488 | True | `fd310d5000f6/07b6287dad8a` |
| save-p32c4-2-S | 4a9c402af2 | _STRUCTURAL_COPY=1 | inspect:cold: 20.13 (20.07); transition:preview+execute: 14.45 (14.25); inspect:draft: 5.52 (5.43); save: 7.30 (7.27); inspect:after-save: 3.00 (2.93) | 1494 | True | `fd310d5000f6/07b6287dad8a` |
| save-p32c4-3-S | 4a9c402af2 | _STRUCTURAL_COPY=1 | inspect:cold: 21.18 (20.96); transition:preview+execute: 14.79 (14.60); inspect:draft: 5.70 (5.67); save: 7.28 (7.22); inspect:after-save: 3.28 (3.25) | 1483 | True | `fd310d5000f6/07b6287dad8a` |
| save-p32c4-4-A | 78293936d1 | - | inspect:cold: 21.75 (21.52); transition:preview+execute: 16.40 (16.22); inspect:draft: 6.86 (6.74); save: 7.62 (7.56); inspect:after-save: 3.27 (3.24) | 1395 | True | `fd310d5000f6/07b6287dad8a` |
| save-p32c4-5-T | 4a9c402af2 | _SHARED_HISTORY=trust-diagnostic | inspect:cold: 21.25 (21.10); transition:preview+execute: 12.27 (12.16); inspect:draft: 5.26 (5.23); save: 7.11 (7.06); inspect:after-save: 2.29 (2.25) | 1293 | True | `fd310d5000f6/07b6287dad8a` |
| save-p32c4-6-H | 4a9c402af2 | _SHARED_HISTORY=1 | inspect:cold: 23.43 (23.24); transition:preview+execute: 19.14 (18.88); inspect:draft: 7.49 (7.44); save: 9.02 (8.97); inspect:after-save: 3.66 (3.65) | 1482 | True | `fd310d5000f6/07b6287dad8a` |

Shrnutí medián (s), hloubka 57:

| fáze | A | S | Δ S | T (diag.) | H (H1) |
|---|---|---|---|---|---|
| Transition preview+execute | 16,28 | 14,62 | −10 % | 12,27 | 19,14 |
| draft Inspect | 6,14 | 5,61 | −9 % | 5,26 | 7,49 |
| Save | 7,56 | 7,29 | −4 % | 7,11 | 9,02 |
| Inspect po Save | 3,59 | 3,14 | −13 % | 2,29 | 3,66 |
| cold Inspect (save běh) | 21,15 | 20,65 | −2 % | 21,25 | 23,43 |
| cold Inspect (inspect běh) | 21,03 | 20,57 | −2 % | – | – |
| warm Inspect | 2,97 | 2,62 | −12 % | – | – |

Hloubka 27: Transition 6,91 → 6,57, Save 3,20 → 3,10, Inspect po Save
1,72 → 1,47, cold 8,20 → 8,56 (inspect běh; S horší, v rozptylu A 7,91–8,48),
warm 1,39 → 1,38 — převážně šum. Peak RSS se mezi A a S neliší
(~1,4–1,5 GiB při Save na hloubce 57, ~0,74 GiB na hloubce 27); T ~1,29 GiB.
Žádný provozní požadavek nepřekročil 120 s. n = 2 na rameno (A/S), 1 pro T/H.

Celková cena jednoho otevření + Save + Inspect po restartu (hloubka 57,
součet mediánů fází save běhu, bez 5 s startu serveru): A 54,7 s, S 51,3 s (−6,2 %). Opakovaná otevření:
každé další warm Inspect A 2,97 s vs. S 2,62 s. S nemá žádný rebuild,
migraci, kompakci ani perzistovanou projekci, takže není co připočíst.

## End-to-end A/S/S/A (celý Run od přípravy) a krátká Full Simulation

Příkaz: `scripts/experiment_e2e_matrix.sh $PY wt-A e2e1 fs/prep 1`, pořadí
A,S,S,A, sekvenčně, nový proces na každý krok. Celý matrix 17 min 15 s.

**1. Celý produkovaný Run** (`build --population 32 --weeks 1 --cycles 1`:
inicializace, `ready()`, každý slot/confirm/transition a růstový cyklus, 20×
explicitní Save → 27 Saved revizí):

| pokus | checkout | wall s | CPU s | Save celkem s | max RSS při Save MiB | revize / uzly / logické znaky |
|---|---|---|---|---|---|---|
| 1-A | 78293936 | 209,8 | 210,9 | 86,7 | 772 | 27 / 2 058 / 12 291 837 |
| 2-S | 00a55730 | 181,8 | 183,5 | 75,9 | 862 | 27 / 2 058 / 12 291 837 |
| 3-S | 00a55730 | 179,0 | 181,3 | 73,7 | 785 | 27 / 2 058 / 12 291 837 |
| 4-A | 78293936 | 197,5 | 199,0 | 81,4 | 781 | 27 / 2 058 / 12 291 837 |

Medián: celý Run A 203,7 s → S 180,4 s (**−11,4 %**), součet Save
84,1 s → 74,8 s (**−11,0 %**). Rozdíl S je větší než rozptyl A (12 s).

**Parita celé databáze** (`experiment_compare_databases.py`, všech 112
tabulek, 2 159 řádků, řádek po řádku): 1-A = 2-S = 3-S = 4-A, **žádný rozdíl**
(exit 0). Normalizované jsou pouze provozní časové sloupce: `created_at`
(branch_fork_commands, branch_revision_audit_events,
branch_saved_revision_checkpoints, branch_saved_revisions,
branch_simulation_commands, official_branch_selection_commands,
player_health_admin_edit_receipts, run_branch_archive_receipts,
run_calendar_extension_receipts), `updated_at` (branch_working_drafts) a
`expires_at_unix` (full_simulation_execution_leases). Saved obálky, těla a
digesty v2 uzlů, content hash, změnová shrnutí, audit, lineage, zápasy a
rally jsou bajtově shodné. Fyzické SHA souborů se liší jen kvůli těmto
časovým sloupcům.

**2. Krátká Full Simulation** (`scripts/profile_native_full_simulation_step.py
--clock global --input fs/prep`, vstup `start.db` SHA `c5c0e406…`, read-only,
Task Center worker, 18 revizí):

| pokus | src strom | passed | scénář wall s | CPU s | maxrss MiB | worker wall s |
|---|---|---|---|---|---|---|
| fs-1-A | 51d83735 | True | 51,30 | 48,69 | 662 | 13,18 |
| fs-2-S | afa6b227 | True | 49,26 | 47,19 | 675 | 13,29 |
| fs-3-S | afa6b227 | True | 48,57 | 45,56 | 661 | 12,88 |
| fs-4-A | 51d83735 | True | 47,63 | 45,90 | 692 | 12,53 |

Medián A 49,47 s vs. S 48,92 s — **v šumu** (krátká historie, 18 revizí).
Vlastní digesty historie skriptu (112 tabulek, 18 revizí, 60 629 304 B
payloadu) jsou ve všech čtyřech pokusech shodné. Přímé porovnání
`slot-worker.db` najde jediný rozdíl v `full_simulation_tasks.payload_json`:
`events[*].at_unix`, `heartbeat_unix` a hashový řetěz `fingerprint/previous`
nad nimi — tentýž rozdíl je i mezi 1-A a 4-A, jde tedy o provozní čas úlohy,
nikoli o sportovní ani Saved data.

## Correctness gate

Skutečné HTTP/SQLite testy (nikoli jen komponentové), spuštěné na zdrojovém
stromu této větve (`src` beze změny od `4a9c402`; běh na `00a55730`):

| běh | soubory | výsledek |
|---|---|---|
| A (`78293936`, bez příznaků) | `test_saved_v2_http.py`, `test_native_long_run_cold_lineage.py`, `test_saved_v2_bounded_cold_lineage.py` | 30 passed, 0 skipped (12 min 11 s) |
| S (`BETA_ENGINE_EXPERIMENT_STRUCTURAL_COPY=1`) | tytéž 3 soubory + `test_calendar_global_slots.py` (28 testů vč. `__dict__` izolace, retry/rollback, restore, fork, restart) + `test_native_fork_source_projection.py` (10) + `test_experiment_history_copy_arms.py` (7) | **75 passed, 0 failed, 0 skipped** (22 min 31 s; JUnit `tests=75 failures=0 errors=0 skipped=0`) |

Oprava dřívějšího průběžného hlášení: údaj „1 skipped“ nebyl doložen — první
log gate postrádal souhrnný řádek. Opakovaný běh se souhrnem i JUnit
potvrzuje 0 přeskočených.

Nové testy `test_experiment_history_copy_arms.py` ověřují: shodu grafu a
aliasingu strukturální kopie s `deepcopy` (pickle porovnání), izolaci při
mutaci kopie přes `__dict__`, delegaci tříd s vlastním `__deepcopy__` a
předání memo hintů, obě ramena `_copy_decoded_value`, že H sdílí jen
prokázané segmenty, že `MatchResult` prokázat nejde, a že trust režim je
oddělený diagnostický příznak.

## Tamper matice (disposable kopie, nový proces, cold Inspect)

`scripts/experiment_tamper_matrix.py <p32c1 fixture> <out>` — na kopii po
odstranění insert-only triggerů (jako útočník) a s cílem na **starší**
dosažitelnou revizi (8. od konce), nikoli HEAD:

| případ | A | S | důvod (shodný v A i S) |
|---|---|---|---|
| control | 200 | 200 | – |
| changed_node_bytes (změna 1 číslice, stejná délka) | 409 | 409 | v2 node e7004f61ec17 does not match its digest |
| truncated_node_body (přerušený zápis, ztracený konec těla) | 409 | 409 | v2 node e7004f61ec17 does not match its digest |
| missing_node | 409 | 409 | v2 node e7004f61ec17 is missing for this Run |
| invalid_content_hash | 409 | 409 | Saved Revision … failed content integrity validation |
| foreign_run_envelope | 409 | 409 | v2 Saved envelope belongs to a different Run |
| foreign_branch_owner | 409 | 409 | Global slot command source is not an actual earlier reachable Saved owner |
| downgraded_inline_payload | 409 | 409 | v2 Run contains an inline (downgraded) Saved payload |
| orphan_uncommitted_node (přerušený Save před řádkem revize) | 200 (očekáváno) | 200 (očekáváno) | neodkazovaný uzel nemění autoritu |

Verdikt `all_expected = True` pro A i S. Odpovědi `control` a `orphan_uncommitted_node` mají v A i S shodné SHA `640e23feb696f985…` (= odpověď neporušené fixture v A/S/S/A matici). SHA vstupní fixture `67665acd…` se nezměnilo. Žádný případ necílí na HEAD — všechny míří na starší dosažitelnou revizi, takže verifikace jen HEAD by je nezachytila.

Opakovaný Save, retry a rollback po selhání post-write verifikace pokrývají
`test_saved_v2_http.py::test_failed_postwrite_verification_rolls_back_nodes_and_row`,
`test_native_long_run_cold_lineage.py::test_failed_extension_save_rolls_back_without_promoting_any_proof`
a retry/rollback/fork/restore testy v `test_calendar_global_slots.py` (v gate
výše). Rameno S nemění žádnou z těchto cest — mění jen to, jak se vytvoří
obranná kopie již ověřených dekódovaných dat.

## Hypotézy a jejich stav

| hypotéza | stav | důkaz |
|---|---|---|
| Nový fyzický layout (delta/checkpoint) výrazně zrychlí Cold Inspect | **zamítnuto pro dnešní stav** | bajtová vrstva ~4,5 s z ~21 s; zbytek je povinný replay a objektová vrstva |
| H1: sdílení prokázaně neměnných segmentů | **negativní, uzavřeno** | 2 502 sdílených vs. 116 333 odmítnutých, pomalejší ve všech fázích |
| H1b: pickle místo deepcopy | **negativní, uzavřeno** | pomalejší než strukturální kopie, jiné chování aliasů pro vlastní typy |
| S: strukturální kopie | **pozitivní, skromné** | −10 % Transition, −13 % Inspect po Save, bajtová parita |
| T: horní mez sdílení | **diagnostika** | −25 % Transition, −36 % Inspect po Save; odemknutelné jen zmrazením domény |

## Omezení

- Dlouhý W15 test chybí (artefakt expiroval); závěry jsou z 32hráčových
  fixture do hloubky 57 revizí. Podíl objektové vrstvy na W15 (1 040 hráčů)
  je extrapolace, nikoli měření.
- n = 2 na rameno; rozdíly < ~5 % jsou v šumu jednoho kontejneru.
- Fixture jsou vlastní (deterministické, popsané příkazem), nikoli sdílený
  vstup protokolu.
- S zkracuje jen konstantu O(historie) kopie; asymptotiku nemění.

## Další krok

1. Zmrazit doménové modely match/historie (MatchResult, MatchContext, Player,
   HiddenCareerTraits; list → tuple, dict → mapovací proxy nebo tuple párů,
   `frozen=True`) — jde o změnu doménového kontraktu, potřebuje rozhodnutí
   vlastníka. Pak lze sdílení segmentů ledgeru dokázat typem (cena O(Δ)) a
   horní mez T se stane kandidátem.
2. Teprve potom měřit append-only ledger v úložišti (delta uzly pro
   `sporting_checkpoint.state.events`), protože až tehdy bude bajtová vrstva
   významný podíl.
3. Zopakovat matici na W15/W16 shodném vstupu, pokud vlastník dodá kopii se
   SHA `3f443dd3…`.

## Soubory

- `src/beta_engine/infrastructure/db/structural_copy.py` (S)
- `src/beta_engine/infrastructure/db/immutable_history.py` (H, T)
- `src/beta_engine/infrastructure/db/native_fork_source_projection.py` (volba ramene)
- `tests/infrastructure/test_experiment_history_copy_arms.py`
- `scripts/experiment_incremental_history.py`, `experiment_ab_matrix.sh`,
  `experiment_e2e_matrix.sh`, `experiment_summarize.py`,
  `experiment_compare_databases.py`, `experiment_tamper_matrix.py`,
  `experiment_copy_arms.py`
