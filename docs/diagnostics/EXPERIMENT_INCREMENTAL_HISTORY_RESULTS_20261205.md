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
  Save −4 %, cold Inspect −2 %; při hloubce 27 převážně v šumu. Výstupy jsou
  bajtově shodné s A (content hash, fingerprint HEAD, SHA odpovědí, celé DB
  po E2E — viz níže), correctness gate a tamper matice drží verdikt.
- **H1 (sdílení prokázaně neměnných segmentů ledgeru) je negativní** a je
  uzavřena: dnešní doménové modely (MatchResult, MatchContext, Player,
  HiddenCareerTraits — nefrozen, list/dict pole) nejdou dokázat jako neměnné,
  takže se sdílí 2 502 segmentů a 116 333 se odmítne; důkaz stojí víc, než
  ušetří (Transition +18 %, Save +19 %).
- **H1b (pickle round-trip místo deepcopy) je negativní** (0,86–1,18 s vs.
  strukturální 0,68–1,08 s; mění sdílení aliasů jen pro jiné typy, nepřijato).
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

ATTEMPTS_TABLE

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

E2E_SECTION

## Correctness gate

GATE_SECTION

## Tamper matice (disposable kopie, nový proces, cold Inspect)

`scripts/experiment_tamper_matrix.py <p32c1 fixture> <out>` — na kopii po
odstranění insert-only triggerů (jako útočník) a s cílem na **starší**
dosažitelnou revizi (8. od konce), nikoli HEAD:

TAMPER_SECTION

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
