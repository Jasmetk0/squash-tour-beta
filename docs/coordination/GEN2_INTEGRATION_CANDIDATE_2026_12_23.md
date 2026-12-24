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

`src/` je proti `c1d57f6eb`, tedy proti čistému spojení uvedených PR, beze změny s jedinou výjimkou: `gen2_managed_admin.py` vrací pevný text místo textu výjimky (nález CodeQL, odpověď je stejná).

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

## 4. Akceptace

Aktuální výsledky a čísla jsou v popisu PR #2399, aby jejich doplnění neměnilo ověřený commit. Kód v `src/` je ve všech
uvedených bězích stejný.

- **Regrese:** celá backendová sada ve 12 částech a testy Gen II ve čtyřech režimech přepínačů. První běh 51411892705 našel 7
  selhání (popsaná níže) a režimy zastavil časový limit. Opakování na konečném commitu dělá workflow
  `gen2-integration-regression.yml`, které podle názvu testu ověří, že každý proběhl právě jednou. Výsledek je v popisu PR.
- **Platformy:** kariéra 1 040 hráčů do W14 (1 493 zápasů) na Windows, Linuxu x64 a ARM, bez přepínačů i s kombinací C.
  Sportovní otisk je všude stejný. Uložená identita je stejná v rámci jedné verze Pythonu, protože ji obsahuje.
- **Pád programu:** `tools/check_gen2_kill_resume.py` kariéru osmkrát násilně ukončil (SIGKILL), z toho čtyřikrát kolem
  Save. Čtyřikrát se obnovil rozpracovaný stav, `integrity_check` byl vždy v pořádku a dohraná kariéra je totožná
  s nepřerušenou.
- **Režimy přepínačů:** první běh měl limit 120 minut. Se zapnutými přepínači prošlo 1 525 testů a 26 selhalo, ostatní tři
  režimy limit přerušil asi na 91 %. Všechna selhání mají příčinu v testech nebo v nastavení zkoušky, ne v enginu:
  - 21 testů používá zjednodušenou náhradu runtime, která nemá údaje potřebné pro `ARCHIVE_FACTS`, a 1 test počítá
    dekódování, které přepínač vynechá. Tyto testy teď výslovně zkoušejí úplné čtení, přepínač má vlastní testy.
  - Test přihlášek v2 (3×) a nástroj pro měření (2× v regresi) závisely na pořadí testů: ledger čte svůj profil už při
    importu. Testy si profil nově nastaví samy.
  - `test_internal_gen2_migration_play_replay_and_gen1_fallback` četl počítadla, do kterých psal i kompilovaný zápis
    zapnutý jiným testem. Test ho teď pro referenční větev vypne.
  - V režimu `verify` navíc 24 testů skončilo hláškou `Requested verification requires the compiled model encoder`.
    `TERMINAL_DIGEST_REUSE=verify` kompilovaný zápis vyžaduje a tyto testy běží záměrně bez něj. Odmítnutí je správné,
    tato kombinace se zkoušet nemá.
- **FAX `following` a `seven`:** noční chyby způsobil limit 120 s v HTTP klientu testu, ne špatný výsledek. Limit je teď
  600 s, ověřuje ho běh 51417242424.

## 5. Měření

Úplná čísla: `docs/testing/GEN2_INTEGRATION_MEASUREMENTS_20261223.md`.

`tools/measure_gen2_integration.py`, běh 51404162546, vždy celé porovnání na jednom stroji a jedna kariéra najednou.

| Část | Obsah |
|---|---|
| A, B, C a C, B, A | S0 a celá S1; A = #2388, B = kandidát bez přepínačů, C = kombinace z oddílu 2; týdenní RNG v1, protože #2388 v2 nemá |
| E1, E2 | dvě sezóny, přihlášky v1 a v2 se stejnou identitou kariéry |
| L1, L2 | dvě sezóny a tři sezóny ve formátu v2 |
| Replay | samostatný proces, bez audit anchoru, referenční implementace v Pythonu |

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

## 7. Podmínky pro merge

1. Fast CI Final je zelené na přesném konečném commitu.
2. Regrese nemá nevysvětlenou chybu.
3. A, B a C mají stejný sportovní výsledek a stejnou uloženou identitu.
4. Úplný Replay prošel a strom procesů zůstal pod 8 GiB.
5. Přepínače zůstávají vypnuté a v2 zůstává volbou nové kariéry.
6. Radim merge výslovně schválil. Do `buuk` se nic nemerguje automaticky.

## 8. Zbývající rizika

- Uložená identita obsahuje přesnou verzi Pythonu. Otisky z 3.11 a 3.12 se proto liší i při stejném sportu.
- Kandidát je ověřený jen na délku změřených sezón. Kariéra na desítky sezón ověřená není.
- Každé otevření a Restore znovu ověřuje minulá Finals, čas roste s délkou kariéry.
- Přihlášky v1 ukládají při každém rozhodnutí všechny dřívější přihlášky, databáze roste kvadraticky. Řeší to v2.
- Klasická nativní cesta (mimo L5) má po několika týdnech požadavky kolem 100 s.
- Občasné selhání desktopové aplikace na Windows (krok `desktop-acceptance` a Windows preview, stejně i na #2360): prohlížeči selhalo spojení s místním serverem s chybou `ERR_NO_BUFFER_SPACE`. Je to známá chyba Chromia ([crbug 572515601](https://crbug.com/572515601)), engine ji nezpůsobuje. Opravu obsahuje Playwright od verze 1.65.0, proto je zámek závislostí pro Windows zvýšen z 1.64.1 na 1.65.0. Přímý záznam chyby je z jednoho běhu; u starších selhání podrobnosti chybí, jejich průběh tomu ale odpovídá.
  Příčina není známá. Při dalším selhání se vypíše obsah stránky a síťové požadavky.
- Bodový výpočet Gen I vyžaduje body za semifinále kvalifikace i tam, kde se nehraje.
- Přepínače mimo kombinaci C nejsou v kombinaci změřené na celé sezóně.
- Nález CodeQL v `gen2_managed_admin.py` (text výjimky v odpovědi) je opravený. Potvrdí to až nová analýza.
- SonarCloud a CodeScene hodnotí celý souhrnný rozdíl proti `buuk` a jsou červené stejně jako u #2387.
- Historie ověřovací větve se při merge commitu přenese do `buuk`. Volba merge commit nebo squash je na Radimovi.
