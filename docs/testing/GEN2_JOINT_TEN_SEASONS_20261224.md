# Deset FAX sezón na společném enginu (24. 12. 2026)

Měřený strom: `a15006683` (Draft PR #2412), přesně ten, na kterém je potvrzená první sezóna proti #2388.
Běh: [51578419408](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51578419408), větev s měřením `ffd55765` přidává jen nástroj
a workflow. Všechna čísla jsou naměřená, odhady jsou tak označené.

## Výsledek

- Deset celých sezón prošlo bez chyby: 760 turnajů, 52 580 zápasů, 10 Finals.
- Uložená kariéra je po každé z deseti sezón **totožná** s nočním během staršího kódu `9abf0938` (stejný HEAD root,
  po desáté sezóně `85c4c6b7…`). Navržený profil tedy nezměnil ani jeden výsledek.
- **Simulace se stářím kariéry téměř nezpomaluje.** Druhá sezóna trvala 680 s, desátá 710 s.
- **Paměť při otevření už není překážkou dlouhé kariéry.** Po deseti sezónách je špička 1 779 MiB, v noci to bylo 4 809 MiB.
- **Restore je po deseti sezónách zhruba dvakrát rychlejší** (190 s proti 431 s) a otevření po něm ve stejném procesu trvá 6 s
  místo 654 s.
- **Hlavní zbývající překážka je první otevření po spuštění programu.** Po deseti sezónách trvá 591 s, s vypnutými
  přepínači 705 s. Navržený profil to řeší jen částečně.

Noční a dnešní běh měly každý jiný stroj. Rozdíly časů mezi nimi proto nejsou párové měření, porovnání paměti
a velikosti databáze na stroji prakticky nezávisí.

## Zátěž

FAX v0.3, 1 040 hráčů, seed 2030001, 61 týdnů a 76 turnajů na sezónu, plán 25 sezón, přihlášky v2, `logical-week.v2`.
`ubuntu-24.04`, 4 jádra, AMD EPYC 9V74, Python 3.12.10. Zapnutý je navržený profil z #2412, hlavní proces a nejvýš 4 pomocníci,
`VERIFIED_HEADS=process`. Vypnuté zůstaly `stored`, `SEALED_MATCHES`, `FINALS_DIRECT_EVENTS` a `DENSE_ARCHIVE`.

## Sezóna po sezóně

Celá kariéra běžela v jednom procesu bez restartu, 7 136 s. Sezóna 0 je příprava bez turnajů.

| Sezóna | čas s | CPU hlavního procesu s | hlavní proces / špička stromu MiB | největší WAL MiB | databáze MiB | revizí | noční běh: čas s | noční běh: špička stromu MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 69 | 75 | 482 / 689 | 5.0 | 93 | 68 | 90 | 547 |
| 1 | 640 | 592 | 2 686 / 3 698 | 8.8 | 812 | 635 | 1 389 | 3 031 |
| 2 | 680 | 640 | 3 217 / 4 383 | 10.0 | 1 562 | 1 202 | 1 418 | 3 535 |
| 3 | 682 | 647 | 3 375 / 4 476 | 10.0 | 2 316 | 1 769 | 1 434 | 3 621 |
| 4 | 682 | 650 | 3 462 / 4 606 | 10.0 | 3 068 | 2 336 | 1 464 | 3 700 |
| 5 | 692 | 654 | 3 521 / 4 654 | 10.5 | 3 825 | 2 903 | 1 459 | 3 750 |
| 6 | 698 | 656 | 3 578 / 4 720 | 11.1 | 4 585 | 3 470 | 1 492 | 3 790 |
| 7 | 695 | 660 | 3 597 / 4 776 | 11.5 | 5 343 | 4 037 | 1 537 | 3 822 |
| 8 | 711 | 671 | 3 643 / 4 747 | 11.8 | 6 098 | 4 604 | 1 488 | 3 830 |
| 9 | 734 | 696 | 3 680 / 4 807 | 12.1 | 6 857 | 5 171 | 1 525 | 3 851 |
| 10 | 710 | 673 | 3 697 / 4 787 | 12.4 | 7 614 | 5 738 | 1 550 | 3 877 |

Čas zahrnuje i kontrolní čtení nástroje mezi příkazy.

- Od druhé do desáté sezóny přibylo 4 % času. V nočním běhu to bylo 9 %.
- Databáze roste rovnoměrně o 750 až 760 MiB za sezónu a WAL zůstává do 13 MiB. Počty záznamů jsou stejné jako v noci, velikost se liší o méně než 0,1 %.
- Špička stromu je o 900 MiB vyšší než v noci, protože běží pomocné procesy. Od třetí sezóny roste asi o 45 MiB za sezónu
  a po deseti má do limitu 8 GiB rezervu 3,3 GiB. Součet počítá sdílené stránky u každého procesu znovu, je tedy horní mezí.

## Jednotlivé operace podle stáří kariéry

Průměrné CPU hlavního procesu na jeden příkaz v sekundách.

| Příkaz | za sezónu | S1 | S2 | S5 | S10 | nejdelší jediný v S10 s |
|---|---:|---:|---:|---:|---:|---:|
| Odehrání slotu | 304 | 0,98 | 1,04 | 1,05 | 1,07 | 4,1 |
| Přechod týdne | 60 | 1,40 | 1,71 | 1,80 | 1,91 | 3,6 |
| Rozhodnutí o přihláškách | 49 | 1,31 | 1,41 | 1,42 | 1,41 | 2,0 |
| Los | 75 | 0,45 | 0,50 | 0,50 | 0,49 | 1,0 |
| Potvrzení výsledku | 76 | 0,30 | 0,34 | 0,36 | 0,37 | 1,4 |
| Přijetí do Finals | 1 | 12,68 | 13,64 | 17,39 | 22,20 | 16,2 |
| Přechod sezóny | 1 | 1,38 | 1,34 | 1,36 | 1,50 | 1,3 |

Vedle přechodu týdne je jediná operace, která se stářím znatelně roste, přijetí hráčů do Finals: asi o 1 s za sezónu, jednou ročně.
Nejdelší jediný příkaz sezóny se zkrátil ze 76 s v noci na 16 s.

## Otevření, audit, Restore a pokračování

Každý řádek je nový proces nad kopií databáze. Druhé číslo je noční běh.

| Po sezónách | první otevření s | audit s | Restore s | otevření po Restore ve stejném procesu s | špička při otevření MiB | špička při Restore MiB |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 47 / 62 | 8 / 10 | 14 / 29 | 3 / 13 | 1 483 / 1 481 | 1 430 / 1 422 |
| 3 | 150 / 190 | 23 / 28 | 39 / 95 | 4 / 137 | 1 613 / 1 996 | 2 054 / 2 372 |
| 5 | 262 / 352 | 39 / 47 | 67 / 168 | 5 / 278 | 1 682 / 2 740 | 2 148 / 3 156 |
| 10 | 591 / 714 | 94 / 96 | 190 / 431 | 6 / 654 | 1 779 / 4 809 | 2 250 / 5 251 |

- Restore cílí na revizi těsně před posledními Finals. Obnovený root se shoduje s nočním během ve všech čtyřech případech.
- Pokračování po Restore prošlo vždy: nový proces, otevření a 9 příkazů do dalšího týdne. Otevření v novém procesu po Restore trvalo
  9, 99, 201 a 513 s, protože `VERIFIED_HEADS=process` si ověření pamatuje jen v rámci jednoho procesu.
- Audit je zde kontrola proti uloženému audit anchoru, ne úplný Replay.

### Výchozí stav s vypnutými přepínači

| Po sezónách | první otevření s | audit s | špička MiB |
|---|---:|---:|---:|
| 1 | 51 | 8 | 1 500 |
| 3 | 160 | 23 | 1 624 |
| 5 | 312 | 39 | 1 704 |
| 10 | 705 | 102 | 1 787 |

Nástroj v tomto režimu ponechává kompilovaný zapisovač a jednu čtečku. Výchozí stav se tedy otevře v paměti stejně úsporně jako profil. To platí pro otevření a audit. **Neplatí to pro hraní:** simulace
s vypnutými přepínači v tomto běhu není a jiné měření u ní ukazuje výrazně vyšší paměť (viz dokument společného kandidáta).

## Co s délkou kariéry ještě roste

Otevření a Restore jsem místně rozebral profilem na kariéře po 1, 2 a 3 sezónách (Python 3.12.3, absolutní časy zvyšuje profil).

- **Otevření:** asi 80 % času tvoří nové ověření všech minulých Finals, skoro celé z toho čtení a kontrola zápasů, které určily
  vítěze turnajů sezóny. Každé minulé Finals přidá zhruba stejně, růst je tedy v této části úměrný počtu sezón.
- Na GitHubu přidala jedna sezóna k otevření nejdřív 52, potom 56 a mezi pátou a desátou 66 s. Část rozdílu vysvětluje paměť hotových
  losů: v první sezóně ušetří většinu stavění, od třetí už téměř nic. Zbytek vysvětlený nemám a mírně nadproporcionální růst
  proto nevylučuji.
- **Restore:** jedna sezóna přidala nejdřív 12 až 14 s, mezi pátou a desátou 25 s. V počtech volání jsem do třetí sezóny
  nadproporcionální růst nenašel, příčina zrychlení růstu je otevřená. Stejný tvar měl i noční běh.

Zkrátit první otevření zásadně umí dnes jen `VERIFIED_HEADS=stored`, který mění model důvěry a podle Radimova rozhodnutí zůstává
vypnutý. Druhá cesta je zrychlit samotné ověření Finals beze změny záruk. To je nová práce po integraci, teď ji nezačínám.

## Test 25 sezón: návrh

Nic z toho neběží. Podle Radimova pokynu neopakuji nákladné testy bez důvodu, test má proto smysl jednou, na konečném stromu.

**Odhad z naměřeného růstu:** odehrání 25 sezón asi 5 hodin, databáze 19 GB, špička stromu asi 5,5 GiB, otevření asi 2,1 GiB
a kolem 25 až 35 minut.

Úloha na GitHubu smí běžet nejvýš 6 hodin a databázi nelze mezi úlohami předat, protože repozitář je veřejný. Proto dvě nezávislé úlohy:

| Úloha | Obsah | Odhad |
|---|---|---:|
| A | 25 sezón v jednom procesu bez kopií databáze, stejné hodnoty po sezónách | 5,1 h |
| B | 20 sezón, potom otevření s auditem, Restore a pokračování | 5,3 h |

- **Projde**, když prvních deset sezón dá stejné rooty jako tento běh, strom zůstane pod 8 GiB, poslední sezóna nebude o víc
  než 15 % pomalejší než druhá a Restore i pokračování po 20 sezónách uspějí.
- **Neprokáže** otevření po 25 sezónách ani Windows. To může ověřit jen dlouhý běh na Radimově počítači nebo zašifrované
  předání databáze, které potřebuje jeho klíč.
- Oba běhy jsou těsné. Když úloha limit nestihne, zůstanou po ní platné hodnoty dokončených sezón.

## Co běh neprokazuje

- Úplný Replay deseti sezón. Ověřený je pět sezón v noci a tři na segmentovaném Replay, obojí starší kód.
- Windows, ARM a ovládání přes Admin.
- Pozdější commity #2412. Do `f1df5bc7a` mění v `src` jen Admin, čtečky historie, profily, umístění FAX kalendáře a hledání OpenSSL
  v zabalené aplikaci, ne simulaci, otevření ani Restore. Prošel jsem rozdíl, běh jsem neopakoval.
- Úplnou shodu ve skupině Finals. V těchto deseti Finals nenastala, takže její chybějící řešení test nezachytí.

## Opakování

```
git checkout ffd557655
python -I tools/build_gen2_canonical.py
python tools/measure_gen2_long_career.py play career.sqlite --seasons 10 --planned 25 --snapshots 1,3,5,10 $PROFILE --output out
python tools/measure_gen2_long_career.py check out/s10.sqlite $PROFILE --restore rev-005717 --output check-10.json
python tools/measure_gen2_long_career.py check out/s10.sqlite --plain --output check-10-switches-off.json
```

`PROFILE` je v `.github/workflows/gen2-ten-seasons-20261224.yml` v témže commitu.
