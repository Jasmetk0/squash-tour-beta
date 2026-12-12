# EXPERIMENT — DO NOT MERGE | Gen II-L5, otevření rozehrané W20

Základ [#2136](https://github.com/Jasmetk0/squash-tour-beta/pull/2136) měřil vytvoření ovladače od 2,44 s na začátku W20 po 21,53 s před publikací. Zkouška používá stejnou populaci 1 040 hráčů, stejné Edice 026 a 027, stejných 86 zápasů W20 a stejný začátek i konec měřeného otevření.

**Cíl pod 10 s byl splněn v obou pokusech B před publikací.** Otevření trvalo v pořadí A/B/B/A 16,914 / 8,265 / 8,694 / 17,349 s. Také při samostatném průchodu W14–W21 se tentýž stav otevřel za 8,376 s. Rozdíl mezi úvodem týdne a rozehraným týdnem se podařilo zopakovat. Původních 21,53 s slouží jako historický údaj. Úsporu počítám z nových měření A na stejném stroji.

Čas a CPU jsou průměry dvou pokusů, RSS je vyšší ze dvou maxim při otevření. Dva pokusy na variantu popisují tento běh, nezaručují dobu otevření na jiném stroji.

| Bod | Čas A (s) | Čas B (s) | Úspora | CPU A (s) | CPU B (s) | RSS A (KiB) | RSS B (KiB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Začátek W20 | 2,643 | 1,879 | 28,9 % | 2,638 | 1,875 | 337 068 | 338 168 |
| Před slotem 8 | 17,047 | 8,141 | 52,2 % | 17,030 | 8,131 | 923 144 | 924 280 |
| Před publikací | 17,131 | 8,479 | 50,5 % | 17,111 | 8,472 | 941 116 | 942 444 |
| W21 | 2,508 | 1,647 | 34,3 % | 2,500 | 1,644 | 330 512 | 331 808 |

Špička RSS před publikací se mírně zvýšila o 1 328 KiB (přibližně 1,3 MiB). Přínos je v čase a CPU.

## Proč cena mezi W20 a W21 klesne

L5 drží v otevřeném týdnu celý seznam událostí od přechodu včetně uzavřených slotů tohoto týdne. Každý obsahuje stav hráčů před slotem, jeho Edice a výsledky se záznamy výměn, časové osy a únavy. Při novém otevření se načtou a ověří všechny. Vstupy mají postupně 0, 84, 86 a po uzavření W20 opět 0 zápasů v aktivním okně. Po publikaci přejdou zápasy do autentizované uzavřené historie. Měření nevyžaduje změnu archivu.

Čítače L5 v obou variantách zaznamenaly postupně 37 570 149, 123 359 664, 126 691 888 a 38 809 802 přečtených bajtů (688, 703, 707 a 765 objektů). Před publikací prochází `_decode_cp` devět událostí. Původní `json.loads` vytvoří pro každou z nich celý dočasný strom jen kvůli výběru typu. Poté tentýž text přečte validátor modelu. Přibývají alokace a GC opakovaně prochází stále větší množství živých objektů.

Nejvíc času zabraly průchody nejstarší generací. Před publikací jich A provedlo 36 za 8,774 s, v této generaci neuvolnilo žádný objekt. B provedlo jeden za 1,144 s. Celkový čas GC klesl z 9,284 na 1,152 s. Zmizelo i devět samostatných volání `json.loads` pro výběr typu (3,630 s včetně případného GC). Při vývoji samotný výběr typu v jednom čtení stále potřeboval 15,61 s a samotné odložení GC 11,31 s. Tyto orientační pokusy sloužily k výběru opravy.

[Samostatný profil](profile.jsonl) obsahuje osm dalších procesů s `cProfile` a měřením GC. Profiler zpomaluje běh. Řádky zde nepatří do A/B/B/A. Sloupce zahrnují vnořená volání a časy GC se s nimi překrývají. Nelze je sčítat.

| Bod | Varianta | Open (s) | GC (s) | Počty GC 0/1/2 | `_decode_cp` (s) | `json.loads` pro typ (s) | Výpočty plánu | Čas plánu (s) | K‑24 (s) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Začátek W20 | A | 3,334 | 1,046 | 2095/190/14 | 0,922 | 0,502 | 9 | 0,107 | 0,118 |
| Začátek W20 | B | 2,132 | 0,185 | 6/0/1 | 0,292 | 0,000 | 9 | 0,118 | 0,080 |
| Před slotem 8 | A | 19,905 | 9,415 | 8526/774/36 | 13,829 | 2,755 | 274 | 3,316 | 1,651 |
| Před slotem 8 | B | 11,343 | 1,103 | 6/0/1 | 6,781 | 0,000 | 274 | 3,303 | 1,529 |
| Před publikací | A | 20,540 | 9,284 | 8931/812/36 | 15,079 | 3,630 | 282 | 3,456 | 1,848 |
| Před publikací | B | 11,473 | 1,152 | 6/0/1 | 6,948 | 0,000 | 282 | 3,446 | 1,504 |
| W21 | A | 3,096 | 0,968 | 2106/191/15 | 0,734 | 0,379 | 10 | 0,139 | 0,109 |
| W21 | B | 2,172 | 0,175 | 6/0/1 | 0,305 | 0,000 | 10 | 0,115 | 0,081 |

V obou profilech před publikací proběhlo 5 068 volání `rallies.validate_event` a 282 výpočtů `NativeCanonicalDrawBinding.plan`. Z toho po 86 vyžádaly `canonical_evidence`, `slot_match_id` a `match_seed`, 20 připadlo na `validate_sources` a čtyři na `verify`. Tyto kontroly zůstaly zachované.

## Opt-in a hranice platnosti

1. Jen pro označený Save L5 s K‑27, `G2_FAX_V4=1`, `G2_FAX_W21=1` a novým `G2_FAX_OPEN=1`. Změna platí při sémantickém otevření. Replay sám používá původní cestu. Výchozí režim, běžné operace po otevření, modely, formát a sportovní pravidla zůstávají.
2. [Výběr typu](../../../src/beta_engine/experiment_gen2/fax_open.py) vychází z [#2114](https://github.com/Jasmetk0/squash-tour-beta/pull/2114). Pydantic vybere typ podle `schema_version` při přísném načtení celého původního textu. Uchovává se jen přeložené schéma. Shodu kanonického kódování ověří [L5 při výpočtu K‑24](../../../src/beta_engine/experiment_gen2/runtime_l5.py) i proti SHA‑256 každé uložené události. Například dvě stejná pole s totožnou hodnotou nemohou projít jako jediný klíč. Všechny původní kontroly vnořených modelů zůstávají.
3. Automatický GC cyklů se na dobu dekódování odloží. Počítání referencí pokračuje. Existující `_step_scope` před zmrazením haldy stále zavolá úplné `gc.collect()`, započítané do otevření. Před návratem nebo při výjimce se obnoví předchozí stav. Prahy se nemění. Nevzniká žádná trvalá paměť dříve přijatých vstupů.
4. **GC je vlastností celého procesu.** Tento pokus je určen pro samostatný proces s jedním vláknem. Pokud už GC neběží, otevírající vlákno není hlavní, běží další Python vlákno nebo je vypnuta stávající úplná kolekce L5, řízení GC se přeskočí. Výběr typu a kontrola bajtů zůstávají. Kontrola počtu vláken na vstupu nebrání pozdějšímu vzniku jiného vlákna. Jde o omezení použití v serveru, které samostatný běh neřeší.

## Postup měření

- A je přesný checkout `472c7ce3244f0bc6a4777926fb93e88b60c7a0c9`, B je `48d21a489cc51d27b9fc6e88345201ea06341ef5`. Implementace `fa90beaf9f08473a21a573a89c4cf1ff10f93764`, ověření proti #2136 `bf9f1fcf5c23b6600ca2470f0e4452f6c7ce6b9a`. B přidává k již ověřenému kódu jen měření a samostatné testy. Stejný měřicí skript načítá v každém procesu modul runtime příslušného checkoutu.
- Linux x86‑64, AMD EPYC 9V45, kvóta 4 CPU, 16 GiB, Python 3.11.16, SQLite 3.53.1, `PYTHONHASHSEED=0`. Žádný pool při srovnání. Samostatný průchod správnosti zachovává čtyři workery a sériovou kontrolu 85 zápasů. První zápas se hraje samostatně kvůli restartu uprostřed slotu.
- [Příprava](../../../scripts/experiment_gen2_fax_open_fixture.py) ověřila původní SHA‑256 W14 a W21. V kopii W14 přehrála skutečné příkazy z W21 přes Execute a Save. Po každé revizi vyžadovala původní kořen. Ve čtyřech bodech pořídila zálohu SQLite přes její API. [Identita záloh](fixtures.json) zahrnuje hash souboru, kořen, Tour a checkpoint. Hlavička databázové zálohy může mít vlastní počitadlo SQLite.
- [Měření](../../../scripts/experiment_gen2_fax_open_bench.py) spouští pro každý bod A/B/B/A sekvenčně, vždy v novém procesu nad čerstvou kopií ověřenou SHA‑256. Studený je proces, disková cache operačního systému se nemaže. Čas kopírování ani spuštění interpretu není zahrnut do `open`. CPU je čas procesu, RSS je maximum do daného bodu (KiB). `process` v surových datech zachycuje celou životnost podprocesu od spuštění po ukončení.
- Po otevření W20 se provede první zápas, poslední slot, případně přechod s publikací. `save` měří výhradně `rt.save` po příkazu. `through_save` měří úsek od vytvoření ovladače až do konce Save. Každý následník musí souhlasit s původním kořenem #2136, Tour, checkpointem a týdnem. Soubory SQLite po stejné operaci jsou porovnány bajtově pomocí SHA‑256. Ve W21 není v tomto rozsahu další operace k uložení.


## Všechny pokusy A/B/B/A

[Časy a kontrolní otisky všech procesů](runs.jsonl) jsou v pořadí měření. Časy v tabulce uvádím v sekundách. Špičky RSS jsou v KiB. Konec procesu zahrnuje i ukončení runtime, mimo čas otevření. Každý řádek má vlastní PID.

| Bod | Pokus | Open | CPU otevření | RSS po otevření | Save | Celý proces | RSS procesu |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Začátek W20 | 1A | 2,748 | 2,742 | 337 068 | 0,042 | 5,676 | 351 624 |
| Začátek W20 | 2B | 1,658 | 1,653 | 338 168 | 0,042 | 4,585 | 352 996 |
| Začátek W20 | 3B | 2,101 | 2,096 | 338 168 | 0,041 | 5,084 | 352 868 |
| Začátek W20 | 4A | 2,538 | 2,534 | 336 840 | 0,043 | 5,351 | 351 788 |
| Před slotem 8 | 1A | 17,359 | 17,343 | 923 144 | 0,043 | 26,041 | 1 043 500 |
| Před slotem 8 | 2B | 8,187 | 8,177 | 924 280 | 0,044 | 16,923 | 1 044 868 |
| Před slotem 8 | 3B | 8,095 | 8,086 | 920 044 | 0,044 | 16,659 | 1 051 316 |
| Před slotem 8 | 4A | 16,735 | 16,717 | 919 204 | 0,044 | 25,225 | 1 050 588 |
| Před publikací | 1A | 16,914 | 16,894 | 941 116 | 0,302 | 25,516 | 1 053 384 |
| Před publikací | 2B | 8,265 | 8,256 | 942 444 | 0,318 | 16,412 | 1 054 988 |
| Před publikací | 3B | 8,694 | 8,687 | 942 428 | 0,310 | 16,783 | 1 054 956 |
| Před publikací | 4A | 17,349 | 17,328 | 935 496 | 0,387 | 26,016 | 1 060 176 |
| W21 | 1A | 2,543 | 2,535 | 330 512 | — | 3,759 | 330 512 |
| W21 | 2B | 1,673 | 1,670 | 331 808 | — | 2,966 | 331 808 |
| W21 | 3B | 1,621 | 1,618 | 331 764 | — | 2,910 | 331 764 |
| W21 | 4A | 2,473 | 2,465 | 330 512 | — | 3,661 | 330 512 |

### Dopad na uložení a celou operaci

Průměr dvou pozorování každé varianty v sekundách. Čas v obou sloupcích Celkem zahrnuje otevření, kontrolu vstupního stavu, Preview, Execute a Save.

| Vstup | Save A | Save B | CPU Save A | CPU Save B | Celkem A | Celkem B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Začátek W20 | 0,043 | 0,041 | 0,043 | 0,041 | 4,204 | 3,464 |
| Před slotem 8 | 0,043 | 0,044 | 0,043 | 0,044 | 22,255 | 13,311 |
| Před publikací | 0,344 | 0,314 | 0,343 | 0,314 | 24,412 | 15,268 |

Před publikací trvalo samotné uložení v pořadí A/B/B/A 0,302 / 0,318 / 0,310 / 0,387 s. Rozptyl A je větší než rozdíl průměrů. Z těchto dat nelze vyvozovat samostatné zrychlení Save. Kód zápisu se neměnil. Ve všech třech bodech s následným Save jsou výstupní bajty ve čtveřici shodné. Otevření W21 ve všech případech ponechalo databázi beze změny.

## Důkazy správnosti

- [Srovnání po fázích](equivalence.json) a [surové časy testů](proof-processes.jsonl). Ověření na `bf9f1fcf5c23b6600ca2470f0e4452f6c7ce6b9a` prošlo dvěma testy během 417,13 s. V každé z 23 fází test [porovnává všechna pole reportu](../../../tests/experiment_gen2/test_g2_fax_w21.py) kromě časů a údajů o paměti s [#2136](../experiment_gen2_fax_w21/reports.json). Všech 21 Save a následných otevření má shodné kořeny, otisky checkpointu a Tour. Závěrečný kořen `923bdd239f663453d07e4762ebd4b045b204be0b88d70d636475612fa8498efb`.
- [Zápasový archiv](../experiment_gen2_fax_w21/matches.jsonl) po opětovném vygenerování souhlasí bajt po bajtu. 313 zápasů, 17 360 výměn, stejná ID, hráči, seedy, skóre a logy. SHA‑256 souboru `e6a5e86589eb20544164c09a97f172aaeb5867dc80c9da944233c80d9eccd1d4`. Úvodní tři zápasy W1 jsou součástí výchozího Saved, sériový replay začíná po migraci W2.
- Stále platí všech 44 přímých účastníků podle W14 včetně 10 změn, 88 započítaných výsledků a 19 886 bodů W21. Shodná publikace `b62790142af6e9f21105b1fc4e0241e942cd5aab8f392a66a4c47a7ea693990c` a produkční otisk checkpointu `08eeef982dfaf36fcfe43e9a74dbd81f3c5f5fad2464f4dbd359d600e76ec8e0`.
- Úplný sériový replay od `saved-revision-b767d57f43ed5675a911b787a4541d5f` bez kotvy skončil na `g2-drive-000135`, 171 kroků, 125 revizí, 117,15392 s. Replay neodhalil žádnou neshodu. SQLite `integrity_check` vrátil `ok`, `foreign_key_check` i pracovní zápisy byly prázdné. Výsledný soubor je shodný s #2136 včetně SHA‑256 `1f0f54bacb17b6c55fd725b6c4ced4d4de212bd51d4538e7318fc80d7a4beacd`.
- Všech 42 odmítnutí ve scénáři a [sedm kontrol při otevření W21](cold.json) souhlasí s původním výsledkem. [Čtyři další kontroly](rejections.json) na kopii skutečné W20 změnily seed, odstranily výměny, použily neznámou verzi a zdvojily tentýž klíč JSON se stejnou hodnotou. [Test](../../../scripts/experiment_gen2_fax_open_reject.py) přepočítá na kopii i vnější otisky, akumulátor a kořen. Všechny případy skončily odmítnutím bez zápisu ze strany enginu. Po zrušení změn souhlasí bajty souboru. Devět cílených testů `pr_critical` prošlo, včetně [ochrany nastavení GC](../../../tests/experiment_gen2/test_g2_fax_open.py).

### Reprodukce

Na Linuxu s Pythonem 3.11.16 a SQLite 3.53.1 z kořene větve s důkazy. První dva příkazy pytest vytvoří W14 a W21. Pokud už jsou k dispozici obě původní SQLite, lze je pro přípravu vstupů předat přímo. Pro měření se obě revize používají v samostatných čistých pracovních stromech.

```bash
export PYTHONPATH="$PWD/src:$PWD/scripts:$PWD" PYTHONHASHSEED=0
export GITHUB_EVENT_NAME=gen2_l5_acceptance
t="$(mktemp -d)"
git worktree add --detach "$t/a" 472c7ce3244f0bc6a4777926fb93e88b60c7a0c9
git worktree add --detach "$t/b" 48d21a489cc51d27b9fc6e88345201ea06341ef5
cd "$t/b"
export PYTHONPATH="$PWD/src:$PWD/scripts:$PWD"
FAX_V4_PAIR=1 FAX_V4_EVIDENCE="$t/pair" python -m pytest -sv tests/experiment_gen2/test_g2_fax_saved.py
G2_FAX_OPEN=1 FAX_W14_DB="$t/pair/l5.sqlite" FAX_W21_EVIDENCE="$t/proof" python -m pytest -sv tests/experiment_gen2/test_g2_fax_w21.py
python -m pytest -v tests/experiment_gen2/test_g2_fax_open.py tests/experiment_gen2/test_g2_fax_saved.py tests/experiment_gen2/test_g2_fax_w21.py -m pr_critical
export G2_L5=1 G2_SHARE=1 G2_INCR=1 G2_K27=1 G2_FAX_V4=1 G2_FAX_W21=1
export BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2 BETA_ENGINE_MATCH_WORKERS=0
G2_FAX_OPEN=1 python scripts/experiment_gen2_fax_cold.py "$t/proof"
G2_FAX_OPEN=0 python scripts/experiment_gen2_fax_open_fixture.py "$t/pair/l5.sqlite" "$t/proof/l5.sqlite" "$t/saves"
G2_FAX_OPEN=1 python scripts/experiment_gen2_fax_open_reject.py "$t/saves"
python scripts/experiment_gen2_fax_open_bench.py series "$t/a" "$t/saves" "$t/runs.jsonl"
python scripts/experiment_gen2_fax_open_bench.py series "$t/a" "$t/saves" "$t/profile.jsonl" --profile
```

Při ověření zde byly použity dochované vstupy W14 a W21 z #2136 s ověřeným SHA‑256. Opakované sestavení W14 v příkazech je určeno pro nové prostředí. Neúspěšný vývojový pokus s chybným importem pomocné funkce skončil před otevřením SQLite. Po opravě importu následovaly průzkumné pokusy, včetně jednoho dalšího otevření A před aplikací úpravy. Do A/B/B/A nezasáhly. Všech 16 měřených a osm profilovaných procesů je vykázáno.

### Doporučení

Ponechat za příznakem pro izolované procesy s označenou testovací kopií. V běžícím vícevláknovém serveru není doložen stejný přínos. Další možné měření se týká opakovaného sestavení plánu losu při kontrole jednoho slotu. Schválení změny produkčního kontraktu, další turnaje po W21, archiv sezon a vydání zůstávají mimo rozsah experimentu.
