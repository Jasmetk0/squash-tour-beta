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

- **Krok 2 — zmrazená historie (rameno X = F + sdílení s důkazem + S,
  opt-in) je pozitivní:** hlavní blokátor důkazu nebyly MatchResult/Player,
  ale 29 modelů historie zápasu bez `frozen=True`, jejichž pole už neměnná
  jsou. Po jejich zmrazení je prokazatelných 99,6 % segmentů a kopie HEAD
  klesne z ~1,1 s na 0,07–0,11 s. Systémově při hloubce 57: Transition −18 %,
  draft Inspect −23 %, Inspect po Save −25 %, warm Inspect −19 %, Save −8 %;
  hloubka 27: Transition −23 %, Save −21 %; celý produkovaný Run −17 %
  (20 Save −17,5 %), krátká Full Simulation −15 %. Parita celé DB, gate
  (75/75) i tamper matice drží. Zbylý čas už je v kanonickém hashování, validaci a porovnání —
  viz sekce „Krok 2“.

- **Fáze 3 — rameno Y (internace neměnné historie) je korektní, ale
  end-to-end neutrální:** Run −1,7 % vůči X (šum), W16 krok ±0 %, RAM
  +16–21 %. Na skutečném 1 040hráčovém W16 nezrychluje celý krok ani X.
  Měření ukázalo, že ~96 % kroku W16 je práce nad historií (sportovní výpočet
  ~4 %) a cold ověření roste s Σ velikostí revizí (10,6 G znaků vs. 106 M
  odlišných). Další řádový posun vyžaduje inkrementálně autentizovaný ledger
  (změna kontraktu, rozhodnutí vlastníka) — viz „Fáze 3“.

Původně doporučený další krok (nyní proveden jako rameno F/X): zmrazit doménové modely match/historie (tuple místo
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

## Krok 2: zmrazená historie (F) a kombinované rameno X

Navazuje na doporučení výše (vlastník: „pokračuj“). Zůstává opt-in a výchozí
chování je A.

**Census** (`scripts/experiment_immutability_census.py`, HEAD p32c4): ze
119 475 segmentů ledgeru (prvky tuple polí modelů) bylo prokazatelně neměnných
jen 3 142. Rozhodující blokátor nebyly MatchResult/Player, ale 29 modelů
historie zápasu (rally, stamina, gameplan, timeline a jejich logy), jejichž
pole jsou **už teď** jen tuple/skaláry/enum, ale chybí jim `frozen=True`
(nejvíc `StaminaBarState` 39 960, `PlayerControlSegmentWorkload` 16 166,
`PlayerStaminaState` 13 320, `RallyControlSegment` 8 083). MatchResult
(list/dict) je v HEAD jen 33×, Player 70×, HiddenCareerTraits 196×.

**Rameno F** (`BETA_ENGINE_EXPERIMENT_FROZEN_HISTORY=1`,
`src/beta_engine/domain/experiment_frozen_history.py`): při importu balíčku,
před vznikem instancí, označí přesně těchto 29 tříd `frozen` a smaže
memoizované setattr handlery. Pydantic pak přiřazení odmítne
(`ValidationError: frozen_instance`), takže zapomenutá mutace by v testech
selhala nahlas. Serializace, kanonické bajty i fingerprinty se nemění.
Prokazatelných segmentů je pak **119 015 z 119 475 (99,6 %)**; zbytek
blokuje `RunCalendar` (213), HiddenCareerTraits (156), dict pole
`CalendarTourReceipt` (72), `CalendarOfficialRankingSnapshot` (12), Player (4)
a MatchContext (3). Produkční kód neobchází `frozen` přes `__dict__` ani
`object.__setattr__` na těchto třídách (prohledáno: výskyty jsou jen ve
validátorech příkazů při konstrukci a `model_construct` nových objektů).

**Rameno X** = F + H (sdílení segmentů s důkazem z aktuálního grafu) + S.

Mikroměření kopie HEAD (hloubka 57, GC vypnutý, `scripts/experiment_copy_arms.py`;
kontrola hodnot, field-setů a struktury aliasů proti `deepcopy`):

| | deepcopy | strukturální (S) | X: důkaz + kopie, čerstvě dekódováno | X: opakovaná kopie (důkazy známé) |
|---|---|---|---|---|
| s | 1,05–1,22 | 0,63–0,86 | 0,57 | **0,07–0,11** |

Pickle originálu a deepcopy se liší jen pořadím iterace množiny
`__pydantic_fields_set__`; proto se porovnává kanonický podpis grafu.

**A/X/X/A** (`scripts/experiment_ab_matrix.sh $PY wt-A abX fx X`, stejné
fixture, nový proces na pokus):

| attempt | checkout | flags | phase wall s (cpu s) | peak RSS MiB | input SHA unchanged | output identity |
|---|---|---|---|---|---|---|
| inspect-p32c1-1-A | 78293936d1 | - | calendar-tour:cold: 8.99 (8.92); calendar-tour:warm: 1.44 (1.42); saved-revisions: 0.41 (0.40) | 643 | True | `640e23fe/640e23fe/84c04ec2` |
| inspect-p32c1-2-X | 7d5638aaa4 | _FROZEN_HISTORY=1,_SHARED_HISTORY=1,_STRUCTURAL_COPY=1 | calendar-tour:cold: 8.81 (8.65); calendar-tour:warm: 1.14 (1.12); saved-revisions: 0.42 (0.42) | 627 | True | `640e23fe/640e23fe/84c04ec2` |
| inspect-p32c1-3-X | 7d5638aaa4 | _FROZEN_HISTORY=1,_SHARED_HISTORY=1,_STRUCTURAL_COPY=1 | calendar-tour:cold: 8.48 (8.41); calendar-tour:warm: 1.23 (1.22); saved-revisions: 0.46 (0.45) | 625 | True | `640e23fe/640e23fe/84c04ec2` |
| inspect-p32c1-4-A | 78293936d1 | - | calendar-tour:cold: 8.29 (8.28); calendar-tour:warm: 1.42 (1.41); saved-revisions: 0.47 (0.47) | 640 | True | `640e23fe/640e23fe/84c04ec2` |
| inspect-p32c4-1-A | 78293936d1 | - | calendar-tour:cold: 22.15 (22.08); calendar-tour:warm: 3.31 (3.28); saved-revisions: 0.69 (0.67) | 1231 | True | `5b1fa0ac/5b1fa0ac/d61433f8` |
| inspect-p32c4-2-X | 7d5638aaa4 | _FROZEN_HISTORY=1,_SHARED_HISTORY=1,_STRUCTURAL_COPY=1 | calendar-tour:cold: 21.77 (21.69); calendar-tour:warm: 2.45 (2.46); saved-revisions: 0.76 (0.76) | 1203 | True | `5b1fa0ac/5b1fa0ac/d61433f8` |
| inspect-p32c4-3-X | 7d5638aaa4 | _FROZEN_HISTORY=1,_SHARED_HISTORY=1,_STRUCTURAL_COPY=1 | calendar-tour:cold: 21.05 (20.97); calendar-tour:warm: 2.72 (2.69); saved-revisions: 0.78 (0.77) | 1201 | True | `5b1fa0ac/5b1fa0ac/d61433f8` |
| inspect-p32c4-4-A | 78293936d1 | - | calendar-tour:cold: 22.22 (22.04); calendar-tour:warm: 3.08 (3.05); saved-revisions: 0.62 (0.61) | 1231 | True | `5b1fa0ac/5b1fa0ac/d61433f8` |
| save-p32c1-1-A | 78293936d1 | - | inspect:cold: 9.26 (9.17); transition:preview+execute: 7.84 (7.77); inspect:draft: 2.44 (2.43); save: 3.84 (3.84); inspect:after-save: 1.55 (1.55) | 736 | True | `9237e2432f2c/c5b32ac30191` |
| save-p32c1-2-X | 7d5638aaa4 | _FROZEN_HISTORY=1,_SHARED_HISTORY=1,_STRUCTURAL_COPY=1 | inspect:cold: 8.48 (8.43); transition:preview+execute: 6.16 (6.03); inspect:draft: 2.01 (1.97); save: 3.39 (3.30); inspect:after-save: 1.62 (1.57) | 723 | True | `9237e2432f2c/c5b32ac30191` |
| save-p32c1-3-X | 7d5638aaa4 | _FROZEN_HISTORY=1,_SHARED_HISTORY=1,_STRUCTURAL_COPY=1 | inspect:cold: 9.16 (9.11); transition:preview+execute: 5.99 (5.89); inspect:draft: 1.78 (1.76); save: 2.94 (2.94); inspect:after-save: 1.45 (1.44) | 723 | True | `9237e2432f2c/c5b32ac30191` |
| save-p32c1-4-A | 78293936d1 | - | inspect:cold: 9.36 (9.32); transition:preview+execute: 7.88 (7.77); inspect:draft: 2.43 (2.41); save: 4.22 (4.23); inspect:after-save: 1.52 (1.53) | 736 | True | `9237e2432f2c/c5b32ac30191` |
| save-p32c4-1-A | 78293936d1 | - | inspect:cold: 23.19 (22.95); transition:preview+execute: 18.15 (17.97); inspect:draft: 6.32 (6.32); save: 8.13 (8.07); inspect:after-save: 3.84 (3.82) | 1514 | True | `fd310d5000f6/07b6287dad8a` |
| save-p32c4-2-X | 7d5638aaa4 | _FROZEN_HISTORY=1,_SHARED_HISTORY=1,_STRUCTURAL_COPY=1 | inspect:cold: 22.50 (22.33); transition:preview+execute: 14.76 (14.61); inspect:draft: 5.25 (5.22); save: 7.62 (7.58); inspect:after-save: 3.08 (3.06) | 1339 | True | `fd310d5000f6/07b6287dad8a` |
| save-p32c4-3-X | 7d5638aaa4 | _FROZEN_HISTORY=1,_SHARED_HISTORY=1,_STRUCTURAL_COPY=1 | inspect:cold: 24.10 (23.92); transition:preview+execute: 15.26 (15.07); inspect:draft: 5.61 (5.57); save: 7.82 (7.83); inspect:after-save: 2.52 (2.48) | 1336 | True | `fd310d5000f6/07b6287dad8a` |
| save-p32c4-4-A | 78293936d1 | - | inspect:cold: 26.52 (26.47); transition:preview+execute: 18.56 (18.39); inspect:draft: 7.75 (7.70); save: 8.61 (8.59); inspect:after-save: 3.57 (3.53) | 1391 | True | `fd310d5000f6/07b6287dad8a` |

Mediány (s):

| fáze | p32c4 A | p32c4 X | Δ | p32c1 A | p32c1 X | Δ |
|---|---|---|---|---|---|---|
| Transition | 18,36 | 15,01 | −18 % | 7,86 | 6,08 | −23 % |
| draft Inspect | 7,04 | 5,43 | −23 % | 2,44 | 1,90 | −22 % |
| Save | 8,37 | 7,72 | −8 % | 4,03 | 3,17 | −21 % |
| Inspect po Save | 3,71 | 2,80 | −25 % | 1,54 | 1,53 | 0 % |
| cold Inspect (inspect běh) | 22,18 | 21,41 | −3 % | 8,64 | 8,64 | 0 % |
| warm Inspect | 3,20 | 2,58 | −19 % | 1,43 | 1,19 | −17 % |

Peak RSS X ≤ A (Save p32c4 ~1,34 GiB vs. 1,39–1,51 GiB). Content hash,
fingerprint HEAD a SHA všech odpovědí jsou shodné s A, SHA vstupů beze změny.
A v této matici běželo pomaleji než v matici ab1 (Transition 18,36 vs.
16,28 s), proto srovnávám jen uvnitř jedné matice.

**Profil Transition s X** (cProfile, `transition.prof`): kopírování už není
dominantní. Zbývá kanonické JSON kódování pro hashe (`canonical_hash` ~1,7 s,
`canonical_json` ~1,0 s pod profilerem), `validate_json` ~2,8 s, pydantic
`__eq__` ~1,8 s (porovnání prefixů historie mezi odděleně dekódovanými
objekty), sha256 řádků ~0,6 s a samotný důkaz neměnnosti ~2,8 s (9 volání na
čerstvě dekódované hodnoty — důkazy vázané na identitu se mezi dekódováními
nepřenesou).

**Correctness X:**
- doménové testy zápasů (183; `tests/domain/test_match_*.py`,
  `test_rally_*.py`, `test_calendar_canonical_match.py`,
  `test_calendar_match_state_hash_once.py`) s F: exit 0, žádná mutace
  zmrazeného záznamu;
- gate (tytéž soubory jako u S) s X: **75 passed, 0 failed, 0 skipped**
  (JUnit, 21 min 10 s, src `7d5638a`);
- nový test: F je opt-in (bez příznaku nic zmrazeno, přiřazení projde),
  s příznakem přiřazení odmítne (samostatný proces);
- tamper matice s X: shodné verdikty a důvody jako A i S ve všech 9 případech.

**End-to-end A/X/X/A** (`scripts/experiment_e2e_matrix.sh $PY wt-A e2eX fs/prep 1 X`,
sekvenčně, bez souběhu jiných úloh; celý matrix 16 min 8 s):

| pokus | checkout | celý Run wall s | CPU s | Save celkem s | max RSS při Save MiB | revize / uzly / logické znaky |
|---|---|---|---|---|---|---|
| 1-A | 78293936 | 201,3 | 203,4 | 84,5 | 766 | 27 / 2 058 / 12 291 837 |
| 2-X | ad8f5dc3 | 164,8 | 166,4 | 68,6 | 710 | 27 / 2 058 / 12 291 837 |
| 3-X | ad8f5dc3 | 158,1 | 160,2 | 65,3 | 713 | 27 / 2 058 / 12 291 837 |
| 4-A | 78293936 | 187,8 | 189,7 | 77,7 | 791 | 27 / 2 058 / 12 291 837 |

Medián: celý produkovaný Run A 194,6 s → X 161,4 s (**−17,0 %**), součet
20 explicitních Save 81,1 s → 66,9 s (**−17,5 %**); obě X pod oběma A.
**Parita celé DB**: 1-A = 2-X = 3-X = 4-A ve všech 112 tabulkách (exit 0;
normalizované jen tytéž provozní sloupce jako u S).

Krátká Full Simulation (Task Center, 18 revizí, `start.db` `c5c0e406…`):

| pokus | src strom | passed | scénář wall s | CPU s | maxrss MiB | worker wall s |
|---|---|---|---|---|---|---|
| fs-1-A | 51d83735 | True | 55,70 | 52,94 | 662 | 14,35 |
| fs-2-X | 4581a6e8 | True | 44,71 | 41,51 | 601 | 11,36 |
| fs-3-X | 4581a6e8 | True | 43,31 | 39,37 | 610 | 10,78 |
| fs-4-A | 51d83735 | True | 47,58 | 45,57 | 683 | 12,55 |

Medián A 51,64 s → X 44,01 s (−14,8 %; A má velký rozptyl, ale obě X jsou
pod oběma A), maxrss X nižší. Digesty historie skriptu shodné ve všech
pokusech; `slot-worker.db` se liší jen v `full_simulation_tasks.payload_json`
klíčích `events[].at_unix`, `heartbeat_unix` a hashovém řetězu
`events[].fingerprint/previous` nad nimi — přesně tytéž klíče se liší i mezi
1-A a 4-A (provozní čas úlohy).

## Fáze 3: rameno Y — internovaná hluboce neměnná historie (6. 12. 2026)

Zadání fáze 3: odstranit opakovanou validaci, důkazy, hashování a
materializaci zpracované neměnné historie; porovnat A (báze `78293936`),
X (nejlepší Gen II) a Y (nová architektura) na stejném vstupu, runneru,
seedech a konfiguraci, včetně reprezentativního 1 040hráčového scénáře.

### Co Y dělá (opt-in `BETA_ENGINE_EXPERIMENT_INTERNED_HISTORY=1`, nad X)

- `history_intern.py`: striktní validace části checkpointu je čistá funkce
  (třída modelu, přesný text). Y ji memoizuje klíčem
  `(model, SHA-256 skutečného textu, délka)` — klíč se vždy počítá z bajtů,
  které se právě validují; žádný uložený digest, deklarovaný fingerprint,
  řádkový hash ani dřívější důkaz klíčem není. Ohraničeno LRU rozpočtem
  znaků (`BETA_ENGINE_EXPERIMENT_INTERN_BUDGET`, výchozí 512 M).
- Uchová se jen hodnota, která je po validaci **prokázaná hluboce neměnná
  z vlastního grafu objektů**: jeden fail-closed průchod (`seal_model`)
  nahradí list/dict pole čerstvé hodnoty za `FrozenList`/`FrozenDict`
  (všechny mutátory vyhodí `TypeError`), ověří frozen modely bez
  extra/private stavu, frozen slotted dataclassy (`RunCalendar`), žádné NaN.
  Cokoli jiného → hodnota se zahodí a volající dostane čerstvou běžnou
  validaci (nikdy napůl zmrazenou hodnotu).
- 7 dalších modelů (`MatchResult`, `SetResult`, `MatchContext`,
  `MatchParticipantContext`, `RetirementRule`, `Player`, `HiddenCareerTraits`)
  je pod Y zmrazeno při importu (jako F). `frozen=True` samo nestačí — proto
  kontejnery a tranzitivní důkaz.
- Žádná brána se nepřeskakuje: vlastnictví, lineage, Saved hashe, replay,
  fyzické digesty uzlů a ostatní kontroly běží na vrácené hodnotě jako dřív.

### Korektnost

| kontrola | výsledek |
|---|---|
| `tests/domain` s F+H+S+Y | **1 590 passed, 0 failed** |
| gate (7 souborů HTTP/SQLite vč. retry/rollback/restore/fork/restart) s Y, 1. běh | 84 passed, **2 failed** — skutečná regrese izolace, viz níže |
| gate s Y po opravě | **88 passed, 0 failed, 0 skipped** (18 min 56 s) |
| finální head `10f406d`: gate s Y / bez příznaků (výchozí cesta) | **88/88** (16 min 20 s) / **88/88** (18 min 29 s); JUnit 0 failures, 0 errors, 0 skipped |
| tamper matice s Y | všech 9 verdiktů shodných s X (`all_expected: true`; poškozené → 409, control/orphan → 200) |
| unit testy Y (11) | passed; jeden z nich našel chybu (NaN uvnitř `FrozenList` by se internovala) — `_nan_free` je nyní fail-closed |
| parita DB, 6 celých Runů A/X/Y | všech 112 tabulek shodných s A (normalizace jen časových razítek) |
| výstupy p32 (12 Save sond, 12 Inspect) | content hash, fingerprint HEAD a SHA odpovědí shodné ve všech ramenech |
| W16 (4 sondy) | content hash `73b8f86f…`, fingerprint `72662512…` shodné; vstup nezměněn |

**Nalezená a opravená regrese:** `GlobalCompetitionCheckpoint.week` je
property do události (`events[2].week`). Pod X obsahují události nefrozen
`Player`/`MatchResult`, takže H je obranně kopírovalo. Pod Y jsou zapečetěné a
H by sdílelo celé události — zápis volajícího přes `__dict__` do jeho
soukromé kopie by se dostal do sdílené historie
(`test_successful_global_save_seeds_next_checkpoint_decode`). Oprava:
sdílení v kopiích má pod Y **vlastní registr důkazů (`COPY_PROOFS`) se
sémantikou X** — kopie sdílí přesně totéž co pod X, nikdy hodnotu
neměnnou jen díky zapečetění Y; `FrozenList`/`FrozenDict` se kopírují na
soukromý `list`/`dict` (tvar reference A). Dekódovací reuse a izolace kopií
jsou dva oddělené kontrakty. Regresní test přidán.

### Měření (sekvenčně, nic jiného neběželo; `src` = `3b40dbb`; 4 vCPU, Python 3.13.18)

W16 sondy běžely až s klientským HTTP timeoutem harnessu (`save --timeout`, jen skript; první běh skončil po 120 s timeoutem testovacího helperu, výsledky zahozeny).

**p32, jednokroková Save sonda (nový proces na pokus, pořadí A X Y Y X A, medián n = 2, s):**

| fixture | rameno | cold Inspect | Transition | draft Inspect | Save | Inspect po Save |
|---|---|---|---|---|---|---|
| p32c4 (57 rev.) | A | 18,10 | 14,02 | 5,47 | 7,01 | 2,81 |
| | X | 18,34 | 11,05 | 3,90 | 5,29 | 1,82 |
| | Y | 17,51 | 10,78 | 4,11 | 5,50 | 1,73 |
| p32c1 (27 rev.) | A | 7,32 | 6,36 | 2,21 | 3,14 | 1,70 |
| | X | 7,58 | 5,46 | 1,64 | 2,78 | 1,14 |
| | Y | 7,18 | 5,79 | 1,39 | 2,48 | 1,23 |

Inspect (nový proces): warm p32c4 A 2,93 / X 2,33 / Y 1,98 s; p32c1
1,22 / 0,97 / 0,88 s; cold v šumu (6,8–7,2 a 19,0–20,0 s).
Peak RSS Save sondy (max přes fáze): p32c4 A 1 528, X 1 503, **Y 1 816 MiB (+21 % vůči X)**; p32c1 737 / 722 / 812 MiB.

**Celý produkovaný Run (1 proces, 20+ Save) a krátká Full Simulation (n = 2):**

| rameno | Run wall (s) | Σ Save (s) | Full Simulation (s) | peak RSS Run (MiB) |
|---|---|---|---|---|
| A | 169,6 / 178,6 | 71,6 / 73,3 | 45,5 / 54,2 | 786 / 773 |
| X | 136,2 / 138,8 | 56,6 / 56,9 | 41,7 / 39,2 | 737 / 704 |
| Y | 139,2 / 131,1 | 57,5 / 55,1 | 38,3 / 34,2 | 712 / 724 |

Run: X −21 % vůči A; Y vůči X −1,7 % (medián 135,2 vs 137,5 s) = **v šumu**.
Full Simulation: X −19 %, Y −27 % vůči A, Y −10 % vůči X — ale n = 2 a A
samo kolísá ±9 %; pouze indicie. Interní čítače Y za celý Run: **24 hitů,
6 missů** — produkční cesta Runu se k memoizované striktní validaci téměř
nedostane, protože horní cache (klíčované celým payloadem) obslouží skoro
všechna čtení.

**W16 (1 040 hráčů, 97 Saved revizí, HEAD 223,5 M znaků; artefakt
15848348524, `input.sqlite` SHA `41755a18…`; pozor: je odvozen z W15, ale
není to W15). Sonda: cold Inspect → další dostupný příkaz (next-slot) →
draft Inspect → explicitní Save → Inspect po Save; pořadí A X Y A, s:**

| rameno | cold Inspect | next-slot | draft Inspect | Save | Inspect po Save | **Σ kroku** | peak RSS |
|---|---|---|---|---|---|---|---|
| A (n = 2, medián) | 179,8 | 80,4 | 48,0 | 62,1 | 24,3 | **394,7** | 8,0 GiB |
| X (n = 1) | 197,8 | 80,5 | 47,4 | 54,1 | 23,8 | **403,6** | 8,0 GiB |
| Y (n = 1) | 190,2 | 82,9 | 52,3 | 50,2 | 19,7 | **395,3** | 9,2 GiB |

Na 1 040 hráčích ani X, ani Y celkově nezrychlují: Save −13 % (X) / −19 %
(Y) a Inspect po Save −19 % (Y) jsou vyváženy cold Inspectem (+6–10 %,
n = 1) a Y navíc naráží na rozpočet (25 vyhozených položek, 530 M znaků
v paměti, +1,2 GiB RSS).

### Proč Y nepřináší, co mechanismus slibuje

- Mechanismus funguje: opakovaný parse HEAD checkpointu p32c4 0,47 s místo
  2,76 s (A), shodný `model_dump_json` i kanonický hash. Miss ale stojí
  víc než A (validace + pečetění + důkaz).
- Stejná událost přichází ve **dvou bajtových podobách**: Saved cesta =
  kanonický span (seřazené klíče, kompaktní, 238 027 znaků), živá cesta =
  `json.dumps` s pořadím vložení (255 514 znaků). Sjednotit klíče nejde bez
  změny pořadí klíčů v dict polích → jiné bajty přepsaného živého řádku →
  porušená bajtová parita DB. Hity proto vznikají jen při opakování téže
  cesty ve stejném procesu, a tam už je obslouží cache nad dekodérem.
- Závěr: **Y je korektní, ale end-to-end neutrální a dražší na paměti.
  Nedoporučuji ho jako kandidáta.** Nejlepším ramenem Gen II zůstává X.

### W16: kde je čas a proč jde o O(N·H)

py-spy (50 Hz, všechna vlákna) W16 cold Inspect pod X, 244 s vzorků:
validace celé Saved lineage 190 s (z toho prevalidace oldest-first 130 s),
plný sportovní replay HEAD soutěže 35 s, kanonické důkazy textu 29 s,
čtení/materializace payloadů 38 s, SHA-256 celých textů revizí
(content hash, spany komponent, fyzický digest) ~43 s, kontroly původu 14 s.

- 97 revizí má dohromady **10,6 G logických znaků**, ale jen **106 M
  odlišných** uložených znaků (15 236 uzlů v2). Uzly se v jednom snapshotu
  už ověřují jednou (`SnapshotCache`), ale každá revize má **plochý
  SHA-256 content hash celého textu** a plnou validaci → cold práce roste
  s Σ velikostí revizí, tj. O(N·H).
- Zkoumaná zkratka (slepá ulička, neimplementováno): SHA-256 je
  Merkle–Damgård, mezistav hashe revize k lze po bajtově ověřeném společném
  prefixu použít pro revizi k+1. Změřeno: polovina sousedních revizí se liší
  už na prvních bajtech; společný prefix je jen 48,3 % (suffix 3,1 %).
  Úspora ≤ ~½ hashovací práce ≈ ≤ 8 % W16 cold Inspect — nestojí za
  složitost.
- Skutečná asymptotická páka je formátová: content hash definovaný nad
  stromem uzlů (Merkle) místo plochého textu + ověření každého uzlu jednou
  za snapshot → cold ověření O(odlišný obsah) = O(H) místo O(N·H). To mění
  definici historického kontraktu Saved hashů (pro nové Runy, jako v2) a
  vyžaduje rozhodnutí vlastníka; v tomto experimentu jen jako návrh.

### W16: z čeho se skládá jeden krok (py-spy, A, 50 Hz)

| endpoint | čas | z toho MatchEngine/simulace |
|---|---|---|
| 3× Inspect (cold, draft, po Save) | 260,4 s | 10,1 s (3,9 %) |
| preview next-slot | 19,7 s | 1,0 s |
| execute next-slot | 59,9 s | 2,5 s — z toho `_verify_installed` 32,8 s, `_context` 17,0 s, instalace 8,6 s |
| Save | 58,9 s | 1,2 s — čtení živého checkpointu 13,1 s, capture 11,3 s, flush 8,5 s, původy 6,5 s, závislosti 6,1 s |

**~96 % kroku 1 040hráčového Runu je dekódování, ověřování, hashování a
serializace už zpracované historie; sportovní výpočet je ~4 %.**

### Dopad na ambici „50 sezón × 200 turnajů × 2 000 hráčů < 1 h“

Změřeno: jeden týdenní příkaz + Save při 1 040 hráčích a 97 revizích stojí
~140 s (next-slot 80 s + Save 62 s) plus ověření (draft 48 s, po Save
24 s) a každý z nich roste s historií. Žádné z ramen S/F/H/X/Y to
nemění řádově. Cíl vyžaduje, aby cena kroku nezávisela na délce historie:
oddělit aktuální runtime stav od historického ledgeru, ledger
autentizovat inkrementálně (Merkle/hash-chain, ověřit Δ a vazbu na rodiče)
a nereplayovat ani nedekódovat celou historii v každém kroku. Je to změna
kontraktu úložiště a ověřování, ne lokální optimalizace — viz „Další krok“.

## Hypotézy a jejich stav

| hypotéza | stav | důkaz |
|---|---|---|
| Nový fyzický layout (delta/checkpoint) výrazně zrychlí Cold Inspect | **zamítnuto pro dnešní stav** | bajtová vrstva ~4,5 s z ~21 s; zbytek je povinný replay a objektová vrstva |
| H1: sdílení prokázaně neměnných segmentů | **negativní, uzavřeno** | 2 502 sdílených vs. 116 333 odmítnutých, pomalejší ve všech fázích |
| H1b: pickle místo deepcopy | **negativní, uzavřeno** | pomalejší než strukturální kopie, jiné chování aliasů pro vlastní typy |
| S: strukturální kopie | **pozitivní, skromné** | −10 % Transition, −13 % Inspect po Save, bajtová parita |
| T: horní mez sdílení | **diagnostika** | −25 % Transition, −36 % Inspect po Save; odemknutelné jen zmrazením domény |
| F: chybějící `frozen` na modelech historie zápasu je hlavní blokátor důkazu | **potvrzeno** | prokazatelné segmenty 3 142 → 119 015 (99,6 %) |
| X: F + sdílení s důkazem + S | **pozitivní** | Transition −18 až −23 %, Inspect po Save −25 %, warm −19 %, celý Run −17 %, Full Simulation −15 %; parita celé DB, gate i tamper drží |
| Y: internace striktní validace neměnných částí historie (nad X) | **neutrální/negativní, uzavřeno** | korektní (gate 88/88, tamper, parita DB); Run −1,7 % vůči X (šum), Full Simulation −10 % (n = 2, nejisté), W16 krok ±0 %, RAM +16–21 %; 2 bajtové podoby téže události, horní cache už obslouží opakování |
| Midstate SHA-256 po ověřeném společném prefixu revizí | **zamítnuto měřením** | společný prefix sousedních W16 revizí 48 %; úspora ≤ ~8 % cold Inspect |
| Cena kroku na 1 040 hráčích je sportovní výpočet | **vyvráceno** | ~4 % kroku; ~96 % je práce nad historií O(H) |

## Omezení

- Fáze 3: W16 je odvozen z W15, ale není to W15 (W15 vstup nebyl k
  dispozici); X a Y na W16 n = 1, A n = 2. Full Simulation n = 2 s
  rozptylem A ±9 %. p32 a Run n = 2 na rameno.
- Dlouhý W15 test chybí (artefakt expiroval); závěry jsou z 32hráčových
  fixture do hloubky 57 revizí. Podíl objektové vrstvy na W15 (1 040 hráčů)
  je extrapolace, nikoli měření.
- n = 2 na rameno; rozdíly < ~5 % jsou v šumu jednoho kontejneru.
- Fixture jsou vlastní (deterministické, popsané příkazem), nikoli sdílený
  vstup protokolu.
- S zkracuje jen konstantu O(historie) kopie; asymptotiku nemění.

## Další krok

**Po fázi 3 (doporučení):** lokální optimalizace objektové vrstvy (S, X, Y)
jsou vyčerpané — na 1 040 hráčích už nemění cenu kroku. Řádová změna
vyžaduje změnu kontraktu ověřování historie (rozhodnutí vlastníka):

1. **Autentizovaný inkrementální ledger:** content hash nových Runů nad
   stromem uzlů (Merkle) nebo hash-chain událostí; nová revize = ověření Δ
   + vazby na rodiče z aktuálních bajtů. Cold ověření O(odlišný obsah)
   místo O(Σ revizí); per-step ověření O(Δ).
2. **Oddělit runtime stav od ledgeru:** krok čte kompaktní aktuální stav
   (hráči, žebříčky, rozpracovaný turnaj) a jen připojuje události; replay
   celé soutěže zůstane pro audit/cold ověření, ne pro každý příkaz.
3. **`_verify_installed` (33 s z 60 s execute na W16) a čtení živého
   checkpointu v Save (13 s)** ověřovat proti právě zapsané Δ, ne opětovným
   dekódováním celého stavu — vyžaduje bod 1, aby ověření zůstalo z
   bajtů, ne z důvěry.
4. Teprve pak měřit 2 000 hráčů / více sezón; dnešní architektura by na
   cíl „50 sezón < 1 h“ nestačila ani s X (změřený krok W16 ≈ 400 s).

Původní body fáze 2:

Krok 1 původního plánu (zmrazení modelů historie) je proveden jako opt-in
rameno F/X výše. Navazuje:

1. **Důkaz typem místo procházení grafu**: třída frozen bez extra/private,
   jejíž všechna pole jsou staticky neměnné typy, je neměnná pro každou
   validovanou instanci; procházet by stačilo jen instance z
   `model_construct`. Odstraní ~2,8 s (pod profilerem) opakovaného důkazu na
   čerstvě dekódovaných hodnotách.
2. **Memo kanonických hashů a porovnání pro prokázaně neměnné segmenty**:
   neměnný objekt má neměnný kanonický hash. Identita-klíčované memo (jako
   PROOFS) by z `canonical_hash`/`canonical_json` a z prefixových porovnání
   udělalo O(Δ). Autorita se nemění: hash se dál počítá z aktuálních bajtů,
   jen se nepočítá znovu pro tentýž neměnný objekt.
3. Převést F ze za-běhu příznaku na `ConfigDict(frozen=True)` přímo v 29
   modelech (vyžaduje rozhodnutí vlastníka pro `buuk`; v experimentu zůstává
   opt-in).
4. Delta layout ledgeru v úložišti až potom, kdy bajtová vrstva bude
   významný podíl.
5. Zopakovat matici na shodném W15 vstupu (SHA `3f443dd3…`), pokud bude
   k dispozici.

## Soubory

- `src/beta_engine/infrastructure/db/structural_copy.py` (S)
- `src/beta_engine/infrastructure/db/immutable_history.py` (H, T)
- `src/beta_engine/infrastructure/db/native_fork_source_projection.py` (volba ramene)
- `src/beta_engine/domain/experiment_frozen_history.py` a `src/beta_engine/__init__.py` (F)
- `tests/infrastructure/test_experiment_history_copy_arms.py`
- Fáze 3 (Y): `src/beta_engine/infrastructure/db/history_intern.py`,
  `frozen_containers.py`, úpravy `immutable_history.py` (COPY_PROOFS,
  dataclass/kontejnerové důkazy), `structural_copy.py`,
  `calendar_sporting_checkpoint.py` (`_interned_part`),
  `experiment_frozen_history.py`; `tests/infrastructure/test_experiment_interned_history.py`;
  `scripts/experiment_event_provability.py`, `experiment_prefix_sharing.py`,
  `experiment_spy_tree.py` (py-spy 0.4.4 jen ve scratch venv, není závislost projektu)
- `scripts/experiment_incremental_history.py`, `experiment_ab_matrix.sh`,
  `experiment_e2e_matrix.sh`, `experiment_summarize.py`,
  `experiment_compare_databases.py`, `experiment_tamper_matrix.py`,
  `experiment_copy_arms.py`, `experiment_immutability_census.py`
