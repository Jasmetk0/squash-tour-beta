# Společný engine proti #2388 na referenční sezóně FAX, 24. prosince 2026

Přímé párové srovnání podle Radimova zadání, bod 3. Běh GitHub Actions
[51571357067](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51571357067),
nástroj `tools/measure_gen2_integration.py` v této větvi.

## Výsledek

Celá příprava S0 a celá turnajová sezóna S1 trvají s navrženým profilem **o 71 až
72 % kratší dobu** než #2388. Uložená kariéra je ve všech sedmi bězích přesně stejná.

| | #2388 | společný strom, vypnuto | navržený profil | profil proti #2388 |
|---|---:|---:|---:|---:|
| Stroj 1, celý běh (průměr dvou) | 2 775 s | neměřeno | 805 s | **−71 %** |
| Stroj 2, celý běh | 1 887 s | 1 157 s | 536 s | **−72 %** |
| CPU všech procesů, stroj 1 / 2 | 2 758 / 1 883 s | – / 1 162 s | 1 439 / 939 s | −48 / −50 % |
| Špička RAM všech procesů, stroj 1 / 2 | 7 967 / 7 965 MiB | – / 5 883 MiB | 3 616 / 3 624 MiB | −55 % |
| Cold Reopen, stroj 1 / 2 | 109 / 72 s | – / 45 s | 58 / 41 s | −46 / −44 % |
| Audit, stroj 1 / 2 | 17,7 / 16,5 s | – / 9,0 s | 9,4 / 8,9 s | −47 / −46 % |
| Restore, stroj 1 / 2 | 46,5 / 33,9 s | – / 21,9 s | 12,5 / 9,4 s | −73 / −72 % |

- Samotný společný strom bez jediného přepínače je na stroji 2 o 39 % rychlejší než #2388.
- Opakování na stroji 1 se lišilo o méně než 1,5 %, rozdíl tedy není šum.
- Čas klesl víc než spotřeba CPU. Rozdíl je práce přesunutá na další jádra. Na
  počítači s méně než čtyřmi jádry bude úspora času menší.
- **Horší je jen paměť při otevření a Restore:** 1 307 až 1 390 místo 1 145 až 1 159 MiB
  (asi o 13 až 21 % víc). Velikost databáze se prakticky nezměnila.

## Co se měřilo

- **#2388:** `f932444adb0aa80e31c272b871f0e6847b1c1861`, tak jak je, bez přepínačů.
- **Společný strom:** #2412 na `a1500668310721e169db5a0612cc9f1a32d93767`. Workflow
  před měřením ověřilo, že `src/` a `config/` jsou s ním shodné.
- **Navržený profil:** COMPLETED_RESULT_REUSE, CPP_WEEK_COMPOSITION,
  ENTRY_EVIDENCE_REUSE, PREPARED_APPLICATION_REUSE, SHARED_FIELD_SETS,
  TERMINAL_DIGEST_REUSE, WEEK_TEXT_REUSE, COMPACT_HISTORY, NATIVE_MATCH_RNG,
  STEP_GC_PAUSE, ARCHIVE_FACTS, FINALS_AHEAD, MATCH_WORKERS, THREADED_DEFLATE,
  CONTENT_GUARD, DRAW_PLAN_REUSE, SAVED_READER, HISTORY_ON_DEMAND a
  VERIFIED_HEADS=process. MAX_READERS nebyl nastavený, ve špičce běželo 7 procesů
  včetně hlavního a pomocného procesu Pythonu.
- **Vypnuté zůstaly** VERIFIED_HEADS=stored, SEALED_MATCHES, FINALS_DIRECT_EVENTS a
  DENSE_ARCHIVE.
- **Zátěž:** 1 040 hráčů, 61 týdnů, 76 turnajů a 5 258 zápasů, seed 2030001. Týdenní
  vývoj `checkpoint.v1` a přihlášky v1, protože #2388 novější formáty nemá.
- **Prostředí:** CPython 3.12.10, stejné zamčené balíčky, nativní modul sestavený ze
  zdroje každé verze. Obě verze měly zapnutý kompilovaný zápis, #2388 běžel sériově.
- **Shoda:** nástroj skončí chybou, pokud se liší výsledek příkazu, uložená revize,
  konečný stav nebo kořen po Restore.

Dřívější dokument #2408 uvádí 5 243 zápasů. To je počet běžných zápasů, 15 zápasů
Finals v něm chybělo. Kariéra i jejích 634 příkazů byly stejně dlouhé jako tady.

## Stroj 1: AMD EPYC 7763, 4 vCPU, 16 GB RAM

Pořadí běhů je pořadí sloupců. Časy jsou v sekundách.

| | #2388 | profil | profil podruhé | #2388 podruhé |
|---|---:|---:|---:|---:|
| Commit | f932444ad | 930823185 | 930823185 | f932444ad |
| Celý běh, čas | 2 785,5 | 810,6 | 799,1 | 2 764,7 |
| Celý běh, CPU hlavního procesu | 2 768,4 | 765,9 | 755,3 | 2 745,6 |
| Celý běh, CPU všech procesů | 2 769,8 | 1 447,0 | 1 431,0 | 2 746,9 |
| Zápasy včetně 15 ve Finals | 5258 | 5258 | 5258 | 5258 |
| Příkazy | 634 | 634 | 634 | 634 |
| S0, čas | 91,0 | 43,7 | 43,3 | 88,3 |
| S0, CPU hlavního procesu | 86,9 | 49,2 | 48,8 | 84,3 |
| S0 Preview | 40,6 | 24,4 | 24,0 | 39,0 |
| S0 Execute | 33,5 | 9,3 | 9,3 | 32,5 |
| S0 Save | 12,8 | 6,1 | 6,1 | 12,8 |
| S1, čas | 2 679,3 | 752,0 | 742,4 | 2 662,3 |
| S1, CPU hlavního procesu | 2 562,2 | 594,3 | 586,9 | 2 543,7 |
| S1 Preview | 840,3 | 245,1 | 240,9 | 837,3 |
| S1 Execute | 1 618,8 | 350,7 | 346,7 | 1 605,3 |
| S1 Save | 117,5 | 50,0 | 49,7 | 117,4 |
| S1 zápasové sloty (304) | 1 227,3 | 386,6 | 381,9 | 1 215,5 |
| S1 rozhodnutí o přihláškách (49) | 262,2 | 109,7 | 108,1 | 261,2 |
| S1 losy (75) | 221,1 | 39,6 | 39,4 | 222,4 |
| S1 vstup do Finals a jejich los | 216,7 | 14,6 | 14,2 | 216,0 |
| S1 přechody týdnů (60) | 398,4 | 73,3 | 72,3 | 396,1 |
| S1 potvrzení turnajů (76) | 249,2 | 21,5 | 21,1 | 247,2 |
| Špička RAM hlavního procesu, MiB | 7967 | 2896 | 2894 | 7963 |
| Špička RAM všech procesů, MiB | 7967 | 3616 | 3592 | 7962 |
| SQLite, MiB | 846,8 | 846,9 | 846,9 | 846,8 |
| Špička WAL, MiB | 9,2 | 9,2 | 9,2 | 9,2 |
| Cold Reopen | 109,1 | 58,6 | 58,3 | 109,4 |
| Cold Reopen, CPU | 109,1 | 63,4 | 63,0 | 109,3 |
| Audit | 17,8 | 9,3 | 9,4 | 17,5 |
| Špička RAM při otevření, MiB | 1146 | 1382 | 1385 | 1158 |
| Restore | 46,8 | 12,4 | 12,6 | 46,2 |
| Restore, CPU | 46,6 | 13,0 | 13,1 | 46,1 |
| Otevření po Restore | 20,3 | 2,5 | 2,4 | 20,0 |
| Špička RAM při Restore, MiB | 1157 | 1307 | 1339 | 1146 |
| Uložená identita | f9a01b360aa3 | f9a01b360aa3 | f9a01b360aa3 | f9a01b360aa3 |
| Sportovní otisk | 4660f7668618 | 4660f7668618 | 4660f7668618 | 4660f7668618 |
| Kořen po otevření | d0b6156ca9e3 | d0b6156ca9e3 | d0b6156ca9e3 | d0b6156ca9e3 |
| Kořen po Restore | 5720cbbea78c | 5720cbbea78c | 5720cbbea78c | 5720cbbea78c |

## Stroj 2: Intel Xeon 6975P-C, 4 vCPU, 16 GB RAM

Pořadí běhů je pořadí sloupců. Každá varianta běžela jednou.

| | profil | přepínače vypnuté | #2388 |
|---|---:|---:|---:|
| Commit | 930823185 | 930823185 | f932444ad |
| Celý běh, čas | 535,6 | 1 157,1 | 1 886,7 |
| Celý běh, CPU hlavního procesu | 525,8 | 1 161,9 | 1 882,2 |
| Celý běh, CPU všech procesů | 938,6 | 1 162,5 | 1 882,9 |
| Zápasy včetně 15 ve Finals | 5258 | 5258 | 5258 |
| Příkazy | 634 | 634 | 634 |
| S0, čas | 29,5 | 37,2 | 61,4 |
| S0, CPU hlavního procesu | 33,7 | 34,4 | 58,5 |
| S0 Preview | 15,8 | 15,9 | 26,5 |
| S0 Execute | 6,5 | 9,5 | 22,8 |
| S0 Save | 4,4 | 9,0 | 9,2 |
| S1, čas | 496,7 | 1 112,0 | 1 815,5 |
| S1, CPU hlavního procesu | 410,6 | 1 046,0 | 1 742,5 |
| S1 Preview | 161,8 | 296,7 | 570,7 |
| S1 Execute | 226,7 | 662,4 | 1 090,1 |
| S1 Save | 37,1 | 81,0 | 84,5 |
| S1 zápasové sloty (304) | 250,9 | 555,0 | 828,8 |
| S1 rozhodnutí o přihláškách (49) | 68,8 | 121,4 | 165,1 |
| S1 losy (75) | 30,3 | 122,3 | 148,3 |
| S1 vstup do Finals a jejich los | 10,0 | 82,6 | 150,8 |
| S1 přechody týdnů (60) | 50,7 | 109,6 | 276,6 |
| S1 potvrzení turnajů (76) | 14,8 | 48,7 | 174,6 |
| Špička RAM hlavního procesu, MiB | 2897 | 5887 | 7965 |
| Špička RAM všech procesů, MiB | 3624 | 5883 | 7965 |
| SQLite, MiB | 846,9 | 846,8 | 846,8 |
| Špička WAL, MiB | 9,2 | 9,2 | 9,2 |
| Cold Reopen | 40,9 | 45,0 | 72,4 |
| Cold Reopen, CPU | 45,5 | 49,6 | 72,4 |
| Audit | 8,9 | 9,0 | 16,5 |
| Špička RAM při otevření, MiB | 1390 | 1401 | 1159 |
| Restore | 9,4 | 21,9 | 33,9 |
| Restore, CPU | 9,9 | 23,2 | 33,9 |
| Otevření po Restore | 1,7 | 9,6 | 14,9 |
| Špička RAM při Restore, MiB | 1355 | 1381 | 1145 |
| Uložená identita | f9a01b360aa3 | f9a01b360aa3 | f9a01b360aa3 |
| Sportovní otisk | 4660f7668618 | 4660f7668618 | 4660f7668618 |
| Kořen po otevření | d0b6156ca9e3 | d0b6156ca9e3 | d0b6156ca9e3 |
| Kořen po Restore | 5720cbbea78c | 5720cbbea78c | 5720cbbea78c |

Sloupce z různých strojů se mezi sebou srovnávat nedají.

## Jak číst metriky

- RAM všech procesů je součet RSS vzorkovaný dvakrát za sekundu. Sdílené stránky
  počítá opakovaně, takže skutečnou spotřebu spíš nadhodnocuje. Protože jde o
  vzorky, může vyjít i nižší než přesná špička hlavního procesu.
- CPU všech procesů obsahuje i založení kariéry a ukončené pomocné procesy.
- Součet Preview, Execute a Save je menší než čas sezóny. Zbytek je práce mimo tyto
  tři kroky, včetně kontrol měřicího nástroje.
- Cold Reopen s auditem a Restore běžely každý v novém procesu. Restore vracel
  poslední revizi před Finals.
- „Otevření po Restore“ běží ve stejném procesu jako Restore. Profil tam smí použít
  důkazy z téhož procesu (VERIFIED_HEADS=process), proto to není studené otevření.
- Limit 8 GiB platil pro společný strom. Jen #2388 měl limit nástroje 10 GiB, protože
  končí asi 225 MiB pod hranicí.

## Zjištění: otisk `checkpoint.v1` závisí na přesné verzi Pythonu

Stejný seed a stejný engine daly na CPythonu 3.12.3 jiný sport (`fad4d2e671c8`) než na
3.12.10 (`4660f7668618`). Týká se to jen staršího týdenního vývoje `checkpoint.v1`, který
toto měření používá kvůli #2388. Text verze Pythonu tam přes otisk checkpointu vstupuje
do losu. Stejně to má i #2388, není to regrese. Výchozí `logical-week.v2` nových kariér
vyšel v obou verzích na celé S0 a S1 sportovně shodně.

Přesnou příčinu, měření a návrh opravy popisuje samostatný dokument
[GEN2_SPORT_RNG_INDEPENDENCE_20261224.md](https://github.com/Jasmetk0/squash-tour-beta/blob/b04e4c1fe5a16639bd440af65d93ba5197d5f430/docs/testing/GEN2_SPORT_RNG_INDEPENDENCE_20261224.md).
Radim 24. 12. rozhodl, že stejný seed má dát stejnou kariéru nezávisle na verzi Pythonu
i systému. Oprava přijde až po integraci #2412 jako samostatný verzovaný kontrakt.

Pro opakování tohoto měření platí, že otisky se smí porovnávat jen v rámci jedné přesné
verze Pythonu. Na 3.12.3 bylo prvních 421 revizí #2388 a společného stromu shodných, dál
jsem to srovnání nedokončil.

## Co z měření neplyne

- Celá sezóna na Windows ani v desktopové aplikaci.
- Víc než jedna turnajová sezóna. Deset sezón na stejném stromu běží zvlášť.
- Přihlášky v2 a výchozí týdenní vývoj, tedy nastavení nových kariér.
- Přínos jednotlivých přepínačů.
- Pozdější commity #2412. Do `602023856` mění v `src/` čtečky Adminu, hledání knihovny
  OpenSSL na Windows a profil FAX pro Admin. Podle čtení změn se simulace netýkají,
  znovu měřené nejsou.

## Jak to zopakovat

    python tools/measure_gen2_integration.py --legs A,N,N-2,A-2 \
        --baseline ../baseline --target 122 --seasons 2 --output out

`--baseline` je checkout #2388. V obou stromech je potřeba nejdřív spustit
`python tools/build_gen2_canonical.py`. Workflow je `.github/workflows/gen2-joint-fax.yml`.
