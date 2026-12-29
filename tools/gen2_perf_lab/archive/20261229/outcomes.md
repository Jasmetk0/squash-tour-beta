# Jak číst neúspěchy a co zůstává otevřené

[Rozcestník](README.md) · [Převzetí změn](branches.md) · [Testy po skupinách](tests.tsv) · [Procesy](processes.tsv)

## Které výsledky patří ke které verzi

| Rozsah | Co lze doložit |
|---|---|
| Referenční FAX na `a67574fa6` | [Replay od kořene](../../results/20261229/fax/root-replay.json) ověřil všech 629 kroků bez kotvy, včetně přechodu do S2 W01. [Odpovědi a kořeny](../../results/20261229/fax/receipts.json) jsou porovnávacím základem. |
| A proti B před změnou čteček | Všech [osm živých průchodů](../../results/20261229/fax/whole.json) mělo shodné výsledné bajty mezi sebou. Porovnání s úsekovou referencí rozlišuje i rozdíl v hlavičce SQLite. Podrobnosti jsou v [postupu kontroly](../../../../docs/testing/GEN2_LAB_LIVE_20261229.md). Pomocné čtečky byly vypnuté. |
| Závěrečný výběr na `809985b26`, Python 3.12.14 | Čtyři sady `final-clean` mají 1 176 spuštění, 1 049 různých případů, 0 selhání, 0 chyb, 0 přeskočených. `reader-fix` je dřívějších 48 úspěšných spuštění stejných jmen. [Přesné soubory, pořadí a otisky](../../results/20261229/qa.json). Jde o výběr. |
| Lokální Python 3.11.16 na základu i na změně | Vždy dvě chyby sdílené přípravy velkého W52. Na každé verzi nastal **jeden timeout 1 200 s** v úseku 26–53. Replay W52 nezačal. Z kopie základu po pádu bylo na kandidátovi možné provést jen doložený krok 142 → 143 a nové otevření. [Izolované porovnání](../../results/20261229/recovery/isolated.json). |
| Starší [noční běh 52416108389](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/52416108389) na `6378e04be` | [Zachycený výtah](nightly.json) obsahuje 12 souhrnů čtyř runnerů, jména všech problémů a důvody přeskočení s četností. Backend 12 980 celkem, 12 937 prošlo, 33 přeskočeno, 8 selhání, 2 chyby přípravy. W52 zde skončila v úseku 53–78. Frontend 4 508 prošlo a build uspěl. [Ranní hlášení](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8180406211) zahrnuje i Draw, Lucky Loser a objem kalendáře. |

Žádné sady v tabulce nesčítejte mezi sebou. [Regresní protokol](../../../../docs/testing/GEN2_LAB_REGRESSION_20261229.md) obsahuje podrobnosti včetně starších opakování a zbývajících nálezů Ruff. Kompletní Replay FAX od kořene na posledním kódu ani celá přejímka projektu doloženy nejsou.

## Sedm nenulových návratových kódů v měřicím dohledu

V [resources.zip](resources.zip) odpovídají sloupci `key` soubory `run/logs/<key>.json` a `.csv`. [measurements.zip](measurements.zip) ponechává i tři prázdné výstupy. Stav procesu má přednost před existencí souboru.

| Klíč | Vysvětlení a navazující důkaz |
|---|---|
| `case-a`, `case-b` | Popsané dva timeouty W52. Wall celého dohledu 1 810,83 a 1 827,99 s zahrnuje přípravu i předchozí fáze. Špička součtu RSS 4 910,0 a 4 844,4 MiB. `run/profiles/case-a-retained.json` a `restart-w52.json` obsahují kontrolu kopie. |
| `switch-one`, `switch-onep` | Jedno CPU, základ, `load` a `load-process`. Kontrola očekávala pomocníka i při nulové kapacitě. `*.progress.json` zachycuje rozhodnutí i stejný otisk ve všech 14 měřeních včetně `switch-a` a `switch-b`. Na čtyřech CPU šest režimů prošlo na každé verzi. Rozpočet během původní chyby na GitHubu neznáme. |
| `transfer05` | Porovnání odmítlo první řádek pomocného `l5_index`. V `run/results/transfer05b.json` je index oddělený, 661 řádků proti 0, a pět povinných tabulek je porovnáno zvlášť. Full pomocný index nepřenáší. |
| `one-slot-2-2` | Pomocná `slot_peak.frame` odmítla předpoklad o obsahu za polem `accepted`. První pokus nelze použít jako výsledek děleného parseru. Srovnání zahrnuje `part-slot-*` a 35 kontrol v `run/results/slot-independent.jsonl`. |
| `alloc-parts-w61` | V `group_mem.py` se rozcházely čítače `fresh`. [Paměťová stopa](memory.zip) se zachovala i pro toto selhání. Následuje `alloc-parts-compare`. [Rozbor rozdílných počtů](../../../../docs/testing/GEN2_LAB_SLOTS_20261229.md) zachovává odmítnutí přísným párováním. |

Samostatný prázdný soubor `verify-data/typed/faults.jsonl` nemá spolehlivě doloženou příčinu. Pozdější `faults-fixed.jsonl` v [nezávislých měřeních](match-portable-review.zip) má vlastní výsledky. Odmítnutí v `verify-data/w06-negative.json` je očekávaná kontrola. Při různém počtu vláken se lišilo 9 komprimovaných těl z 1 483 při shodě rozbalených bajtů.

## Původ selhání ve vývoji

Názvy odpovídají [řádkům původních reportů](tests.tsv). [Výsledky jednotlivých případů](tests.zip) obsahují také záměrné kontroly starého kódu. U pouhého výpisu pytest je k dispozici jen rozsah skutečně zachycený ve výstupu.

| Řada | Co se stalo |
|---|---|
| `history-broad` | 434 ze 436. Problém čistého checkoutu a požadavek dalšího konstruktoru čtečky při jednom CPU. Obě jména jsou mezi 453 případy `history-final`. |
| `reader-negative`, `reader-original`, `typed/extra` | Na původním plánování selhaly 4 z 5 a 4 ze 6. Při nezávislé kontrole se objevilo 58 čtení při limitu 56. [Oprava a umělé zpoždění](../../results/20261229/recovery/reader-dispatch.json) řeší načasování. Rozhodnutí, zda pomocníka vůbec spustit, má vlastní podmínky. |
| `audit/leak-red`, `zip-partial-before`, `zip-reentry-before` | Tři zadržené reference po chybě při auditu, následně 3/3 v `leak-green`. Dvě kontroly ZIPu pro předčasné ukončení zápisu a dvě pro vnořený přístup selhaly před opravou. Viz [povinná dvojice ZIP](branches.md). |
| `restore-window-target` | 18 z 19. Chyběl balíček `official_fax_world`, následně s připraveným vstupem 19/19 v `restore-window-with-fixture`. |
| `life-first`, `life-rank`, `life-control`, `admin-switch-negative` | První vstup pro žebříček postrádal portfolio přihlášek, druhý pokus použil obsazenou cestu SQLite. `life-rank2` prošel. Další dvě kontroly zachytily živé reference při aktivaci a přepnutí. Viz [životnost Adminu](../../../../docs/testing/GEN2_LAB_ADMIN_20261229.md). |
| `sets-real1`, `typed/membership`, `events-flag-before` | Tři chyby přípravy včetně serializace `Result` a chybějícího `G2_INCR`. Při předání `observer` selhalo 35 případů s původní signaturou dekodéru. Pozdější `membership-fixed` má 171/171. Kontrola příznaku před startem čtení zachytila záměnu textu a bajtů. Tyto experimenty se do kandidáta nedostaly. |

## Rozhodnutí pro Claudea

Pořadí práce a důvody zůstávají v [předání](../../../../docs/testing/GEN2_LAB_HANDOFF_20261229.md). Pro výběr dalšího kroku jsou podstatné i následující negativní výsledky.

1. **Blokátory a kompatibilita.** Oddělit chování W52 a kapacitu čteček od opravy pořadí. Ponechat limity. Před případnou integrací konkrétního výběru vyžádat celý Replay, K-27, všechny odpovědi a rally i kontroly vadných archivů. Zbývají cílové Windows, 4 jádra, 8 GB RAM, SSD a víceletý FAX.
2. **Opakované čtení historie W18 a W61.** W61 potřebovala ze 83 událostí jen 4 výsledky z 1 470. [Sdílení polí a cykly](../../results/20261229/recovery/discarded.json) problém nevyřešily. [B až E](../../results/20261229/recovery/ablation.json) měly časový nebo diagnostický kompromis. U E změnila obrácená série výsledek z −5,4 % na +0,7 % wall. [F](../../results/20261229/recovery/large-slots.json) zvýšila cenu vadných dat. [H](../../../../docs/testing/GEN2_LAB_IMPORT_20261229.md) zvýšila paměť po importu. Hlídat PSS i CPU celého stromu, zvlášť u Adminu s regresí času W18 o 9,1 %.
3. **Ověření předka při Restore.** Přes 70 s při návratu W19 → W18. Rozlišit dílčí úsporu kontroly okna, cenu znovuotevření a první čtení dítěte. [Naměřené fáze](../../results/20261229/recovery/restore-w19-w18.json).
4. **Živý Save a Full.** Komprese zabrala [86,61 % času Save W06](../../../../docs/testing/GEN2_LAB_SAVE_20261229.md). [libdeflate 6](../../results/20261229/storage/libdeflate.json) ušetřil na korpusu W61 55,4 % CPU komprese, na W06 narostl objem o 1,64 %. Chybí důkaz v živé cestě. U ZIPu je doložen přínos v paměti, wall je citlivý na souběh.
5. **Match a RNG.** [Obě úpravy rally](../../results/20261229/match/rally.json) snížily počet volání při zachování otisků, mediány času se zhoršily. Rozhodnutí o sestavení posuzovat podle [celého týdne](../../results/20261229/match/fax-window-repeat.json). Žádná změna pravidel, atributů, populace ani ATP.
