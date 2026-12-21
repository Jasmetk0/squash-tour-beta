# Gen II Overnight Endurance & Memory Scaling Report — 2026-12-21

**Draft / HOLD — pouze měření a diagnostika. Žádná změna produkční logiky ani merge do `buuk`.**

## 1. Rozsah, kompatibilita a prostředí

- **Výchozí kandidát (PR #2342):** `e72b5657ddf4b031ec279d2d1cba632cf2a3e71e` (`work/gen2-slot-effect-roster-index-20261220`).
- **Kontrola vůči `origin/buuk`:** `fa4cd02dc5227768f75b3d12d3501a40ded30a68` je **přímým předkem** `e72b5657ddf4b031ec279d2d1cba632cf2a3e71e` (**0** chybějících commitů z `buuk`, **277** commitů nad `buuk`).
- **Izolovaný worktree:** `work/gen2-overnight-endurance-20261221` (žádné existující kariéry ani větve ostatních agentů nebyly dotčeny).
- **Hardware a runtime:** Ubuntu 24.04 x86_64, 4 vCPU, 15 GiB RAM (8 GiB swap), Python `3.12.16`, `PYTHONHASHSEED=0`, `SQUASH_GEN2_SLOT_WORKERS=1`.
- **Nativní C++17 writer (`_g2_canonical`):** zkompilován přes `tools/build_gen2_canonical.py`, `--check` OK, SHA-256 `8f72e48284967c69492f53ee6176dcc9a536c80c4f1828b8b9b40c03d45f659b`. Verifikační testy `test_gen2_native_encoding.py` a `test_gen2_hybrid_handoff.py` v režimu `SQUASH_GEN2_CPP_CANONICAL=verify` prošly (exit code 0).
- **Sportovní konfigurace:** nativní Gen II (`L5Store`/`L5Runtime`, bez migrace z Gen I), `official_fax_world`, `1 040` hráčů, `76` turnajů/sezonu (`75` řádných + `1` FAX Finals s chronological closure), seed `2030001`, start year `2030`, `W=61` / `offset=37`, plánovaný horizont `4` sezony (`304` vlastněných edic, `305` Run týdnů včetně `S0`).
- **Automatizovaný harness:** [`tools/bench_fax_endurance.py`](../../tools/bench_fax_endurance.py) (týdenní JSONL telemetrie bez zámků, bezpečnostní limity RAM ≥ `1 536 MiB`, disk ≥ `5 GiB`, UTC cutoff `2026-12-21T07:00:00Z`).
- **Soukromá data:** SQLite databáze a checkpointy zůstávají pouze lokálně mimo repozitář (`/home/antigravity/Jasmetk0/endurance-data/run2/`); do repozitáře jsou uloženy pouze anonymizované agregáty ([`gen2_overnight_endurance_20261221_summary.json`](results/gen2_overnight_endurance_20261221_summary.json)).

## 2. Provedené běhy a časová osa

| Běh | Rozsah | `run_id` | Proces | Stav |
| --- | --- | --- | --- | --- |
| **Kariéra A (`A_s0_s2`)** | `S0 + S1 + S2` (`ord 0 → 183`) | `run-ac2209593b98ef40e628796550bbc30c` | 1 nepřetržitý proces bez restartu | `completed` + reopen + audit + Restore |
| **Kariéra B Leg 1 (`B_s0_s1`)** | `S0 + S1` (`ord 0 → 122`) | `run-ac2209593b98ef40e628796550bbc30c` | 1 proces, čistý Save + exit | `completed` + reopen + audit + Restore |
| **Kariéra B Leg 2 probe (`B_s2_probe`)** | `S2 W01..W04` (`ord 122 → 126`) | `run-ac2209593b98ef40e628796550bbc30c` | **Nový proces po restartu** | `completed` + reopen + audit |

*Poznámka k metodice (nálezy během noci):*
1. První pokus spuštění byl připojen přes pipe na `tee` a po 10min timeoutu wrapperu skončil na `S1 W30` (`BrokenPipeError`); databáze zůstala čistě uložena a běh byl znovu spuštěn plně odpojeně (`setsid`, přímý zápis do logu) v `run2/`.
2. První spuštění Kariéry B mělo odlišné `--label`, což v `native_creation.create()` vygenerovalo jiný `run_id`, a tedy jinou RNG hierarchii (zachyceno už v `S1 W05`). Běh byl ukončen a nahrazen shodným `run_id` (`run-ac220959…`). Do `tools/bench_fax_endurance.py` byl přidán pevný výchozí `--run-name`, aby k tomu v budoucnu nedocházelo.
3. Kvůli skutečné době běhu (~1,9 h na `S0+S1`, ~2,1 h na `S2`, ~12,5 min reopen a ~13,7 min Restore po `S2`) bylo po dokončení Kariéry A a `B_s0_s1` v časovém limitu `08:00 CET` spuštěno `B_s2_probe` (`S2 W01..W04` po úplném restartu procesu). Plná `S2–S4` Kariéry B nebyla po `08:00 CET` zahajována.

## 3. Determinismus (Kariéra A vs Kariéra B)

- **Identický `run_id` i `branch_id`:** `True` (`run-ac2209593b98ef40e628796550bbc30c`).
- **Porovnané týdny (`ord 0..125`, tj. celé `S0 + S1` + `S2 W01..W04` přes Save a restart procesu):** **`126 / 126` týdnů, `0` neshod** v `head_id` i `head_root`.
- **Konec `S1` (`ord 121 → 122`):** `rev-000634`, `head_root = 08e8f05443263cb9f2571cd2fbbab2947658caeb9fdd31190436906d571cf374`, `ranking_fp = be91fa8ad7edab0747b1a4031c1e3317b26809c86fad9ecc7584127d11125000`.
- **Finals `S1` (`FAX-V03-S01XWTF`):** 100 % shoda všech fingerprintů, 15/15 zápasů a šampiona (`P-2030-GER-0565`).
- **Po restartu na `S2 W04` (`ord 125 → 126`):** `rev-000671`, `head_root = 15797a4fcfae7c02ab7ec800dcfdaa7a930d362ec833f07d8e6ba369f466a723`, `ranking_fp = 3eda199cfba2acb131e622bd124315006c380ba7a315076f439dcd1f25ed1b7b`.
- **Konec `S2` v Kariéře A (`ord 182 → 183`):** `rev-001201`, `head_root = 4d2cd0c49ed6f8f57fed89d9825825f6e2194d6ad9ee268b3208f12e3e1d4ba8`, `ranking_fp = 9736f5db147241cd9960028519562e7b5d8560181dbd76eaf16b1b7b9798baa7`, `saved_state_digest = 35d1b4ea5adc4960f8ab91c9ed2507725e35bc116a1e218982dcd2093dff08ca`, šampion `S2 Finals` (`FAX-V03-S02XWTF`): `P-2030-GER-0085`.

## 4. Výsledky škálování po sezonách (Kariéra A, bez restartu)

Identická sportovní zátěž v `S1` i `S2`: `75` řádných losů, `304` slotů, `5 243` řádných zápasů, `75` confirmů, `1` Finals (`15` zápasů).

| Metrika | Season 0 (Preseason) | Season 1 | Season 2 | Poměr `S2 / S1` |
| --- | ---: | ---: | ---: | ---: |
| Týdny | 61 | 61 | 61 | 1,00× |
| Výměny (`rallies`) | 0 | 292 430 | 303 275 | 1,04× |
| **Celkový `wall_s`** | 165,89 s (2,8 min) | 5 942,62 s (99,0 min) | **7 246,41 s (120,8 min)** | **1,22× (+1 303,8 s)** |
| `entry_s` | 26,95 s | 1 073,04 s (17,9 min) | **1 665,54 s (27,8 min)** | **1,55× (+592,5 s)** |
| `draw_s` | 0,00 s | 569,20 s (9,5 min) | **1 141,56 s (19,0 min)** | **2,01× (+572,4 s)** |
| `slot_s` | 0,00 s | 2 266,52 s (37,8 min) | 2 318,89 s (38,6 min) | 1,02× (+52,4 s) |
| `confirm_s` | 0,00 s | 709,02 s (11,8 min) | 719,11 s (12,0 min) | 1,01× (+10,1 s) |
| `transition_s` | 138,03 s | 953,77 s (15,9 min) | 1 029,72 s (17,2 min) | 1,08× (+75,9 s) |
| `RSS` min–max (MiB) | 275–331 | 328–5 976 | 5 756–7 371 | — |
| `Peak RSS` (MiB) | 334 | 8 063 | 8 645 | 1,07× |
| `DB` na konci (MiB) | 87,5 | 854,1 | 1 811,7 | 2,12× |

### Nejpomalejší týdny v Kariéře A

| Týden | `wall_s` | `preview_s` | `execute_s` | `save_s` | Zápasy (řádné / Finals) | Výměny | `RSS` po týdnu | `Peak RSS` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `S2 W55` (Finals) | **616,17 s** | 302,54 s | 310,72 s | 2,20 s | 0 / 15 | 626 | 7 371 MiB | 8 645 MiB |
| `S1 W55` (Finals) | **550,94 s** | 282,91 s | 265,34 s | 2,03 s | 0 / 15 | 586 | 5 976 MiB | 8 063 MiB |
| `S2 W42` (close) | 230,10 s | 97,45 s | 114,82 s | 10,04 s | 99 / 0 | 6 312 | 6 744 MiB | 8 063 MiB |
| `S1 W42` (close) | 205,44 s | 84,05 s | 104,59 s | 8,77 s | 99 / 0 | 6 162 | 5 722 MiB | 6 449 MiB |
| `S2 W50` | 178,24 s | 87,44 s | 82,89 s | 3,51 s | 15 / 0 | 985 | 6 342 MiB | 8 063 MiB |

### Celková telemetrie Kariéry A (včetně životního cyklu)

- **Wall / CPU:** `15 789,43 s` (4,39 h) / `15 707,99 s` (`user = 15 383,53 s`, `sys = 324,45 s`).
- **Rozpad Preview / Execute / Save:** `preview_s = 4 895,50 s` (31,0 %), `execute_s = 7 264,10 s` (46,0 %), `save_s = 445,65 s` (2,8 %).
- **C++17 canonical writer:** aktivní, **`6 400 601` volání**, **`71,57 GB`** raw bytů, **`0` fallbacků**, `composed_slots = 1 140`, `reused_results = 20 228`.
- **SQLite a WAL:** `1 811,7 MiB` před checkpointem (`WAL = 10,6 MiB`), `1 813,8 MiB` po checkpointu (`WAL = 0 B`, `wal_checkpoint_s = 0,04 s`).

## 5. Vliv restartu procesu (Kariéra A vs `B_s2_probe` na `S2 W01..W04`)

| Týden | `wall_s` A → B | Změna | `preview` A/B | `execute` A/B | `save` A/B | `RSS` A → B (MiB) | `Peak RSS` A → B (MiB) | `head_root` shoda |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `S2 W01` (`o=122`) | 21,11 → **17,96 s** | -14,9 % | 10,14 / 8,95 | 9,68 / 7,90 | 1,19 / 1,05 | 5 863 → **1 012** (-82,7 %) | 8 063 → **1 160** | OK |
| `S2 W02` (`o=123`) | 77,81 → **65,02 s** | -16,4 % | 38,49 / 31,95 | 37,36 / 31,40 | 1,59 / 1,34 | 5 848 → **1 013** (-82,7 %) | 8 063 → **1 160** | OK |
| `S2 W03` (`o=124`) | 158,53 → **152,74 s** | -3,7 % | 54,69 / 52,23 | 92,56 / 89,70 | 5,06 / 4,79 | 5 788 → **1 280** (-77,9 %) | 8 063 → **1 406** | OK |
| `S2 W04` (`o=125`) | 170,54 → **167,93 s** | -1,5 % | 62,16 / 61,56 | 94,94 / 93,56 | 6,16 / 5,76 | 5 780 → **1 731** (-70,1 %) | 8 063 → **1 973** | OK |

- **Peak RSS celého procesu `B_s2_probe` (včetně reopen + auditu na `910,7 MiB` DB):** **`3 219,05 MiB`** (vs `8 063 MiB` v nepřetržité Kariéře A).
- **Cena za restart:** `open_s = 287,71 s` (4,8 min) na `856,3 MiB` DB po `S1`.

## 6. Škálování životního cyklu a obnovy (S1 vs S2)

| Operace | Po S1 (`B_s0_s1`, `856,3 MiB`, `634` revizí) | Po S2 (`A_s0_s2`, `1 813,8 MiB`, `1 201` revizí) | Poměr `S2 / S1` |
| --- | ---: | ---: | ---: |
| `cold_reopen_s` | 317,20 s (5,3 min) | **752,15 s (12,5 min)** | **2,37×** |
| `audit_checkpoint_s` | 61,17 s (1,0 min) | **116,45 s (1,9 min)** | **1,90×** |
| `backup copy_s` | 2,72 s | 4,69 s | 1,72× |
| **`restore_s` (kopie)** | 121,29 s (2,0 min) | **820,93 s (13,7 min)** | **6,77×** |
| `wal_checkpoint_s` | 0,02 s | 0,04 s | 2,00× |

## 7. Naměřené příčiny vs hypotézy

### Skutečně naměřené příčiny
1. **89,3 % zpomalení `S1 → S2` (`1 164,9` z `1 303,8 s`) tvoří `entry_s` (`1,55×`) a `draw_s` (`2,01×`).** Samotná simulace zápasů (`slot_s`: `1,02×`), `confirm_s` (`1,01×`) a `transition_s` (`1,08×`) škálují téměř konstantně.
2. **FAX Finals (`W55`) jsou dominantní lokální špička času i paměti:** `15` zápasů v `S1 W55` trvalo `550,9 s` (9,2 min) a v `S2 W55` `616,2 s` (10,3 min) — přibližně `40×` více času na zápas než běžný týden. Po `S1 W55` poskočilo trvalé `RSS` o `+1,6 GiB` (`4 343 → 5 976 MiB`), po `S2 W55` o `+1,0 GiB` (`6 333 → 7 371 MiB`), i když `played_cont_len` byl `0`.
3. **Restart procesu prokazatelně a dramaticky uvolňuje reziduální RSS:** na `S2 W01` kleslo `RSS` z `5 863` na `1 012 MiB` (`-82,7 %`). V průběhu `S2` pak nepřetržitá Kariéra A držela `RSS` až do `S2 W40` téměř ploché (`~5,8–6,1 GiB`), což potvrzuje recyklaci interních paměťových poolů/aren před další špičkou v `S2 W55`.
4. **`ranking_cache_len` není neomezený leak:** ustálil se na `76–79` položkách v celé `S2` (rolling okno kolem `W=61`).
5. **Životní cyklus roste nejrychleji:** `cold_reopen_s` (`317 → 752 s`, `2,37×`) a zejména `restore_s` (`121 → 821 s`, **`6,77×`** pro `2,12×` DB).

### Hypotézy k následnému profilování (zatím neprokázáno)
- Superlineární skok `restore_s` (`6,77×`) pravděpodobně souvisí s opakovanou re-validací všech předchozích Finals cutoffů a lineárním čtením rostoucí historie předků.
- Skok trvalého `RSS` po `W55` Finals je pravděpodobně kombinací pymalloc/glibc heap high-water-mark fragmentace během `~280–310 s` admission/draw dekódování a dlouhodobě držených objektů; ověření vyžaduje `tracemalloc` snapshot před a po `W55` na izolovaném checkpointu.
- Růst `entry_s` a `draw_s` (`1,55×` a `2,01×`) ukazuje na rostoucí náklad čtení/ověřování uzavřené historie nebo rankingu při sestavování přihlášek a losů.

## 8. Doporučený další postup (podle naměřeného dopadu)

1. **Profilovat `entry_s` a `draw_s` mezi `S1` a `S2`** (89,3 % nárůstu času simulace) — zjistit, co se na každém příkazu znovu načítá nebo hashuje z uzavřené historie.
2. **Profilovat `S1 W55` FAX Finals (`550,9 s`, `+1,6 GiB` RSS)** pomocí krátkého izolovaného běhu s `tracemalloc` a fázovým časováním `finals-admission` / `finals-draw`.
3. **Optimalizovat `cold_reopen_s` (`12,5 min`) a `restore_s` (`13,7 min`)** — bez toho bude restartová strategie i dlouhá 4–25sezonní kariéra narážet na obrovskou režii otevírání a obnovy.
4. **Provozní doporučení pro další noční běhy:** pravidelný restart procesu po sezoně udržuje `RSS` 3–6× níže (v bezpečné rezervě pro 15 GiB RAM), ale vyžaduje zrychlení `cold_reopen_s`. Vždy používat odpojené spouštění (`setsid`, přímý log soubor) a fixní `--run-name`.
