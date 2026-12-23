# Společný integrační kandidát Generation II, 23. prosince 2026

**Stav HOLD.** Draft PR #2399, větev `claude/project-thread-8526wd`, základ PR `buuk` (`fa4cd02dc`). O merge rozhoduje Radim.
`buuk` je předek kandidáta, takže merge commit i squash dají přesně tento strom.

## 1. Co kandidát obsahuje

Výchozí bod je `bb75d533845bf3863c2318c6d0d444701c3a9203` (`verify/gen2-overnight-20261222`). Dřívější změny byly
přeneseny i samostatnými commity, proto jsem porovnal přidané řádky produkčního kódu každého PR se stromem kandidáta.
Chybějící řádky jsou jen ty, které pozdější PR ze stejné řady nahradilo.

| Zdroj | Stav v kandidátovi |
|---|---|
| #2360 | předek |
| #2385 (stejná oprava jako #2388), #2378, #2377, #2371 | obsaženo |
| sekvenční memory recovery (`57b9f9bc`) | obsaženo |
| #2381, #2379, #2376 | obsaženo |
| #2389 | merge `4514e2820` |
| #2391 | merge `e4c9c1943` |
| #2392 (stojí na #2391) | merge `7a8410c90` |
| #2393 | merge `9d331c0f2` |
| #2394 | merge `830489b5f` |
| #2395 | merge `c1d57f6eb` |
| #2375 | **není**, viz oddíl 6 |

Žádný merge neměl konflikt. Šest souborů mění více PR (`runtime_l5.py`, `internal.py`, `history_lookup.py`,
`archive_workers.py`, `canonical_writer.cpp`, `gen2-hybrid-platform.yml`), jejich spojení jsem přečetl. Nezávislý Replay
nepoužívá zapamatovaná fakta archivu, přímé čtení zápasů Finals ani pomocné čtecí procesy.

`src/` je beze změny proti `c1d57f6eb`, tedy proti čistému spojení uvedených PR.

## 2. Přepínače

Všechny mají výchozí stav vypnuto a předponu `SQUASH_GEN2_`.

| Skupina | Přepínače |
|---|---|
| Ověřovaná kombinace C | `COMPLETED_RESULT_REUSE`, `CPP_WEEK_COMPOSITION`, `ENTRY_EVIDENCE_REUSE`, `PREPARED_APPLICATION_REUSE`, `SHARED_FIELD_SETS`, `TERMINAL_DIGEST_REUSE`, `WEEK_TEXT_REUSE`, `COMPACT_HISTORY`, `NATIVE_MATCH_RNG`, `STEP_GC_PAUSE`, `ARCHIVE_FACTS` |
| Mimo kombinaci | `FINALS_DIRECT_EVENTS` (odkládá část validace), `ARCHIVE_READERS` a `INSPECTION_FINE_PARTS` (další procesy a paměť), `REPLAY_READ_REUSE` (méně nezávislý Replay) |

Formát přihlášek `entry_portfolio_result.v2` se volí jen při založení nové kariéry. Bez volby vzniká v1.

## 3. Zbývající chyby z nočního testování

Na začátku selhávalo 19 testů. Osm z nich, které jsem pustil i na dnešním `buuk`, tam selhává stejně. Žádný test není
odstraněný ani přeskočený a žádná produkční kontrola není oslabená.

| Test | Příčina | Druh | Řešení |
|---|---|---|---|
| `test_gen2_manual_checkpoint`, `test_gen2_manual_saved_history_portability` | `tools/phase6_checkpoint_verify.py` při slučování ztratil podporu ručních kariér | **skutečná ztráta kódu** | vráceno z `5634cb395` |
| `test_simulation_api`: větev z neznámé revize | dnes kód 409 místo 404 | zastaralý kontrakt | test čeká 409 a přesnou zprávu |
| `test_simulation_api`: run activity feed | ruční divoké karty a náhrady jsou v Gen I API zrušené | zastaralý kontrakt Gen I | test ověřuje 410 a feed nad dříve uloženými akcemi |
| `test_saved_revision_ranking_guard` | před rezervací zápisu proběhne jedno směrovací čtení | zastaralý kontrakt | povoleno právě toto jedno čtení |
| `test_visible_prospects_api` (2×) | Viewer dnes vyžaduje Saved hranici | zastaralý kontrakt | test zakládá kariéru s uloženou hranicí |
| `test_lucky_loser_authoritative_close`, `test_multi_q_bye_end_to_end`, `test_multi_q_end_to_end` | turnaj ve fixture nemá body za semifinále kvalifikace | testovací podmínka | body doplněny, odmítnutí v produkci zůstává |
| `test_simulation_api`: run prospects | neplatná verze původu kohorty | testovací podmínka | platná verze |
| `test_season_closing_ranking_resolution` | smazaný řádek nebyl zapsán před vložením nového | testovací podmínka | `flush` |
| `test_simulation_api`: pozdní náhrady | chybný přístup k serveru v testu | testovací podmínka | opraveno |
| `test_gen2_native_entry_lifecycle`, `_slot_order`, `_validation`, `_initial_wild_cards` | hráči a hodnoty odpovídaly starému RNG kontraktu | testovací podmínka | výběr skutečných profesionálů |
| `test_fax_setup_opening_frame` | chybný název modulu pro podproces | infrastruktura testu | opraveno |
| `test_gen2_managed_profiles` | otisk platil jen pro Python 3.12.10 | infrastruktura testu | otisky pro 3.11.16 i 3.12.10 |

U Lucky Losera příznak `qualifier` znamená vstup přes kvalifikaci a bodový výpočet ho vyžaduje. Test to teď říká
výslovně a Lucky Losera pozná podle `main_entry_status` a seznamu vítězů kvalifikace.

## 4. a 5. Akceptace a měření

Běží, výsledky doplním po dokončení (běhy 51411892705 a 51404162546).

## 6. Souhra s #2375 (paralelní MatchEngine)

Zkouška proběhla v odděleném pracovním stromu, #2375 ani jeho oprava `ffa4b15a` v kandidátovi nejsou.

- Spojení je bez konfliktu a 19 testů experimentu prošlo.
- V původní podobě experiment na kandidátovi nedostane žádný zápas (0 ze 453). Pozná živý slot podle pozorovatele
  serializace, který kompilovaný zápis celých modelů už nepoužívá. Vrátí se k běžnému výpočtu, výsledek je správný.
- Po úpravě této podmínky (jen ve zkušebním stromu) spočítali čtyři pracovníci všech 453 způsobilých zápasů. Otisk
  kariéry i všech příkazů byl stejný bez přepínačů, s kombinací C i s pracovníky.
- Přínos ve čtyřech bězích po sobě na jednom stroji s kombinací C (1, 4, 4, 1 pracovník): celkem 151,7, 158,4, 145,3
  a 176,6 s. Dva stejné běhy bez pracovníků se liší o 16 %, tedy víc než je rozdíl mezi režimy. Pracovníci přidali asi
  43 s procesorového času a 370 MiB paměti.

Závěr: správnost na tomto vzorku sedí, měřitelný přínos se neprokázal. #2375 nezačleňuji.
