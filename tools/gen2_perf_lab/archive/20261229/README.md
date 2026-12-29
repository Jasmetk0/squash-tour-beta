# Squash Engine · archiv výkonnostní laboratoře po #2478

**Pro hlavního koordinátora, Claudea a Radima · 29. 12. 2026 · HOLD**

[Hlavní předání v #2476](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8191246033) · [Výkonnostní mapa a závěry](../../../../docs/testing/GEN2_LAB_HANDOFF_20261229.md) · [Interaktivní mapa pro otevření offline](mapa.html) · [Původních 78 výsledkových souborů](../../results/20261229/)

Tento dodatek zachovává podklady z celé laboratoře, včetně původních pracovních větví, slepých cest a neúspěchů. Vychází z [předaného SHA `5dbc357198409900b6b98cbdb3fc3c369fb64018`](https://github.com/Jasmetk0/squash-tour-beta/commit/5dbc357198409900b6b98cbdb3fc3c369fb64018). Poslední změna kódu a testů je [`809985b26d1056b7ab647b0bf8eff57f58c2cc2b`](https://github.com/Jasmetk0/squash-tour-beta/commit/809985b26d1056b7ab647b0bf8eff57f58c2cc2b). Strom `src` zůstal `3cadf676e019c42f397601d4910a852b18225b4d`. Archivace neobsahuje nové experimenty, testovací běhy ani zásah do enginu.

| Potřebuji | Kde začít |
|---|---|
| Vybrat změny a dohledat původní implementace | [Větve, SHA a závislosti](branches.md) včetně 17 archivních větví a dvou starších laboratoří. [Rodiče a stromy 104 commitů](revisions.tsv). |
| Ověřit důkazy a sestavit stejné vstupy | [Stažení, příkazy, prostředí a seedy](inputs.md) · [kontrolní součty vydaných souborů](SHA256SUMS) · [inventář 2 118 položek](inventory.tsv) · [rozbalení](unpack.py) |
| Dohledat timeouty, odmítnuté varianty a další priority | [Přehled neúspěchů a rizik](outcomes.md) · [výsledky 93 skupin](tests.tsv) · [historické noční chyby a důvody přeskočení](nightly.json) |
| Porovnat spotřebu CPU, čas, paměť a disk | [366 sledovaných spuštění](processes.tsv) · [časové řady a údaje o prostředí](resources.zip) · [profily CPU](cpu.zip) · [profily alokací](memory.zip) |
| Ověřit determinismus a rozsah historie | [Otisky 629 kroků](../../results/20261229/fax/receipts.json) · [Replay od kořene na základu](../../results/20261229/fax/root-replay.json) · [osm živých simulací](../../results/20261229/fax/whole.json) · [legacy](../../results/20261229/recovery/legacy-profiles.json) |

## Co je v balíčcích

Všechny cesty níže platí po rozbalení do prázdného adresáře podle [návodu](inputs.md). Soubory se stejnými bajty se ukládají jen jednou. Pro čtení v GitHubu lze začít v tabulkách TSV. Pro zobrazení interaktivní mapy stáhněte HTML a otevřete jej v prohlížeči.

| Balíček | Obsah a interpretace |
|---|---|
| [measurements.zip](measurements.zip) | Původní JSON a JSONL ze sérií FAX, Save, SQLite, komprese, auditu, Adminu, Replay, Restore, Fork a Portable. V inventáři 467 cest pod `run/results` a 151 JSON nebo JSONL pod `run/profiles` včetně odkazů na shodná data. Pro živé FAX jsou v `whole-1-A` až `whole-8-B` i časy jednotlivých příkazů. |
| [match-portable-review.zip](match-portable-review.zip) | Měření Match, RNG a překladů, přenosové sondy, nezávislé srovnání čtení, WAL, vadných dat, sdílení polí a negativních kontrol. Cesty začínají `match-data`, `portable-data` nebo `verify-data`. |
| [resources.zip](resources.zip) | 87 670 vzorků z dohledu nad 366 spuštěními, z toho 359 s kódem 0 a sedm s kódem 1. Spojte `processes.tsv` přes `key` s `run/logs/<key>.csv` a `.json`. Pokud vznikly, přikládáme také `.input`, `.src`, `.tools`, `.start.json` a `.runtime.json`. Čas celého procesu zahrnuje režii mimo vnitřní stopky. `ru_maxrss` je špička jednoho procesu. Vzorkované součty RSS a PSS stromu patří vždy k jednomu okamžiku. Prázdné pole nebo `NA` značí chybějící metriku. |
| [cpu.zip](cpu.zip) | Devět původních profilů cProfile převedených z pstats na JSON. Osm kombinací Match a jeden přechod W05 → W06. `functions` indexuje soubor, řádek a funkci od nuly, `stats` obsahuje počty a časy v sekundách, `edges` vazby volajícího a volaného. Funkční časy se překrývají. Pro skutečný CPU čas procesu použijte dohled. |
| [memory.zip](memory.zip) | Sedm stop Memray v JSON se zásobníky, vzorky RSS a haldy, alokacemi ve špičce a při ukončení. Dvě úplné stopy W61 mají navíc CSV se všemi 232 519 a 466 670 událostmi. Dalších pět vzniklo rovnou v agregovaném režimu. Časy vzorků jsou v ms od prvního měření. Živé alokace na konci samy o sobě nedokazují únik. |
| [tests.zip](tests.zip) | 6 644 jednotlivých záznamů ze 68 JUnit včetně opakování. V `outcomes/` odpovídá původní cestě XML soubor JSONL se jménem případu, časem a stavem, případně výjimkou a timeoutem. [Tabulka](tests.tsv) přidává 25 samostatných výpisů pytest. Šest výpisů samotného průběhu bez souhrnu zůstává mimo počty. |
| [sources/](sources/) a [verbatim.zip](verbatim.zip) | Místní sondy, ovladače, analýzy a změny pokusů. Přípona `.txt` označuje zdroj pro čtení. Šest souborů v ZIP zachovává původní mezery a konce řádků. Včetně souborů z Gitu a sdílených kopií obnoví `--helpers` 216 zdrojových souborů a šablonu mapy. |

## Stávající protokoly podle oblasti

| Oblast | Metoda, výsledky a reprodukce |
|---|---|
| Match a RNG | [Distribuce, režimy a propustnost](../../../../docs/testing/GEN2_MATCH_PROFILE_20261229.md) · [překlady a pokusy s rally](../../../../docs/testing/GEN2_MATCH_TRIALS_20261229.md) |
| FAX, sloty a týdny | [Referenční úseky, SQLite, serializace a Replay](../../../../docs/testing/GEN2_DEEP_LAB_20261229.md) · [nepřerušené průchody](../../../../docs/testing/GEN2_LAB_LIVE_20261229.md) · [pomocné procesy](../../../../docs/testing/GEN2_LAB_WORKERS_20261229.md) |
| Ukládání a checkpointy | [Save](../../../../docs/testing/GEN2_LAB_SAVE_20261229.md) · [alternativní komprese](../../../../docs/testing/GEN2_LAB_ZLIB_20261229.md) · [průběžný audit checkpointu](../../../../docs/testing/GEN2_STREAMED_CHECKPOINT_20261229.md) |
| Otevření a obnova | [Admin](../../../../docs/testing/GEN2_LAB_ADMIN_20261229.md) · [velké sloty](../../../../docs/testing/GEN2_LAB_SLOTS_20261229.md) · [Restore](../../../../docs/testing/GEN2_RESTORE_WINDOW_20261229.md) · [Fork](../../../../docs/testing/GEN2_LAB_FORK_20261229.md) |
| Portable a historie | [Full a ZIP](../../../../docs/testing/GEN2_PORTABLE_SAVED_20261229.md) · [import a první čtení](../../../../docs/testing/GEN2_LAB_IMPORT_20261229.md) · [kontrolní varianty](../../../../docs/testing/GEN2_LAB_REPRO_20261229.md) |
| Přezkum | [Nezávislé ověření](../../../../docs/testing/GEN2_LAB_VERIFICATION_20261229.md) · [cílené sady a regrese](../../../../docs/testing/GEN2_LAB_REGRESSION_20261229.md) |

## Integrita a soukromí

[SHA256SUMS](SHA256SUMS) pokrývá všechny soubory této složky kromě sebe. V [inventáři](inventory.tsv) je pro každý logický vstup délka a SHA-256 archivovaných bajtů. `zip:` ukazuje na položku v balíčku, `local:` na soubor v tomto adresáři, `tree:` na soubor od kořene repozitáře, `git:` na konkrétní commit a cestu, `same:` na další řádek inventáře. Přímé čtení jednoho ZIPu proto nemusí zachytit všechna jména.

U 1 956 položek jsou zachované původní bajty. Sloupec `handling` popisuje úpravy ostatních vstupů a prázdné výstupy. Pokud bylo možné porovnat zdrojové bajty přímo, je při změně uveden i původní otisk. U exportů profilů je uvnitř JSON, u JUnit a výpisů pytest v `tests.tsv`. Lokální cesty a adresy v profilech byly zkráceny, identifikátory vláken a adresy alokací mají pořadová čísla. Výstupy měření uchovávají počty, velikosti a otisky kompletních rally. Logika jejich ukládání zůstala zachována.

Soukromé kariéry, databáze, WAL, přenosové balíčky se sportovními daty, binární moduly, interní prostředí a plné diagnostické výpisy se nezveřejňují. Pro budoucí měření se vstupy generují znovu. U chyb a timeoutů rozlišujte skutečně zachycená data od kroků, ke kterým se běh nedostal.
