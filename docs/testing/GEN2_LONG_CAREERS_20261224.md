# Gen II: dlouhé FAX kariéry po sezónách a hustší uložení historie (24. 12. 2026)

**Stav HOLD.** Draft PR #2410, větev `claude/project-thread-4d5cx1-dense-archive`. Nic není mergnuté, nové přepínače jsou vypnuté.
Všechna čísla jsou naměřená, pokud u nich není výslovně slovo odhad.

## 1. Zátěž a nástroj

FAX v0.3, 1 040 hráčů, seed 2030001, 61 týdnů a 76 turnajů na sezónu, plán kariéry 25 sezón, formát přihlášek v2, RNG v2.
Zapnutá je kombinace C z #2399 (`COMBINATION` v `tools/measure_gen2_integration.py`). Kód: `9abf0938` a měřicí nástroj.

`tools/measure_gen2_long_career.py play` odehraje kariéru v jednom procesu a po každé sezóně uloží souhrn. `check` pak nad kopií
v nových procesech změří otevření s auditem, Restore na revizi před posledními Finals, nové otevření a pokračování do dalšího týdne.
Běh: [51472524375](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51472524375), `ubuntu-24.04`, Python 3.12.10, dva různé stroje.

## 2. Sezóna po sezóně

Deset sezón v jednom procesu, stroj B. Sezóna 0 je jen příprava bez turnajů.

| Sezóna | čas s | CPU s | z toho sloty / přechody CPU s | Save s | paměť procesu / špička stromu MiB | největší WAL MiB | databáze MiB | revizí |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 90 | 91 | 0 / 47 | 14 | 462 / 547 | 5.0 | 93 | 68 |
| 1 | 1 389 | 1 411 | 874 / 144 | 122 | 2 887 / 3 031 | 8.8 | 812 | 635 |
| 2 | 1 418 | 1 440 | 870 / 169 | 131 | 3 363 / 3 535 | 10.0 | 1 562 | 1 202 |
| 3 | 1 434 | 1 457 | 873 / 180 | 132 | 3 443 / 3 621 | 10.0 | 2 316 | 1 769 |
| 4 | 1 464 | 1 488 | 888 / 191 | 132 | 3 533 / 3 700 | 10.0 | 3 068 | 2 336 |
| 5 | 1 459 | 1 483 | 875 / 198 | 132 | 3 557 / 3 750 | 10.5 | 3 826 | 2 903 |
| 6 | 1 492 | 1 518 | 890 / 210 | 133 | 3 634 / 3 790 | 11.1 | 4 585 | 3 470 |
| 7 | 1 537 | 1 564 | 912 / 227 | 133 | 3 635 / 3 822 | 11.5 | 5 344 | 4 037 |
| 8 | 1 488 | 1 515 | 878 / 225 | 132 | 3 672 / 3 830 | 11.8 | 6 099 | 4 604 |
| 9 | 1 525 | 1 553 | 894 / 239 | 133 | 3 697 / 3 851 | 12.1 | 6 857 | 5 171 |
| 10 | 1 550 | 1 578 | 905 / 251 | 133 | 3 719 / 3 877 | 12.5 | 7 614 | 5 738 |

Druhý, samostatný běh pěti sezón (stroj A) trval 1 221, 1 295, 1 329, 1 344 a 1 365 s. HEAD root po páté sezóně je na obou
strojích stejný (`545fe78d…`). Po desáté je `85c4c6b7…`.

- Desátá sezóna trvá o 12 % déle než první. Dvě třetiny rozdílu CPU tvoří přechody týdnů, viz oddíl 5.
- Databáze přibývá rovnoměrně 750 až 760 MiB za sezónu, WAL zůstává do 13 MiB.
- Nejdelší jediný příkaz je přijetí hráčů do Finals: 62 s v první a 75 s v desáté sezóně. To řeší #2403.

## 3. Otevření, audit, Restore a pokračování

Každý krok běžel v novém procesu nad kopií databáze. Všechny kroky prošly.

| Po sezónách | první otevření s | audit s | Restore s | otevření po Restore s | pokračování | špička při otevření / Restore MiB |
|---|---:|---:|---:|---:|---|---:|
| 1 | 62 | 10 | 29 | 13 | 9 příkazů do dalšího týdne | 1 481 / 1 422 |
| 3 | 190 | 28 | 95 | 137 | 9 příkazů do dalšího týdne | 1 996 / 2 372 |
| 5 | 352 | 47 | 168 | 278 | 9 příkazů do dalšího týdne | 2 740 / 3 156 |
| 10 | 714 | 96 | 431 | 654 | 9 příkazů do dalšího týdne | 4 809 / 5 251 |

Audit je zde kontrola proti uloženému audit anchoru, ne úplný Replay. Čas otevření roste zhruba lineárně, asi 70 s za sezónu.
Podle odhadu by po 25 sezónách trvalo otevření asi půl hodiny. Řeší to #2409, tady je změřený stav bez něj.

## 4. Úplný Replay pěti sezón

Samostatný proces, bez audit anchoru, zapnutý jen `COMPACT_HISTORY` a kompilovaný zapisovač, limit stromu 8 GiB:
2 902 z 2 902 revizí shodných, 8 977 s, špička stromu 3 370 MiB. Paměť po dvou sezónách téměř neroste:
3 138 MiB u revize 1 101 a 3 341 MiB na konci.

## 5. Co s délkou kariéry roste a proč

- **Databáze** přibývá rovnoměrně. Ve třísezónní kariéře (2 293 MiB těl záznamů) tvoří zápasové
  sloty 69 %, sportovní týdny 12 %, záznamy provedených příkazů 5 % a rozhodnutí o přihláškách 4 %.
  Kvadratický růst formátu přihlášek v1 řeší #2392, ve formátu v2 jsem žádný další nenašel.
- **Přechody týdnů** se s každou sezónou zpomalovaly. `finals_admission_blocker` před každým přechodem a při každém zobrazení
  v Adminu znovu četl a rozbaloval z archivu potvrzení všech minulých Finals, 21 MiB textu po třech sezónách.
  Teď se jen ptá ověřeného adresáře klíčů, zda potvrzení existuje (`has_receipt`, stejná úprava jako v #2407).
  Po třech sezónách trvá dotaz 4 ms místo 297 ms a čte 226 KiB, se stejnou odpovědí. Přepínač není potřeba.
  Tabulka v oddílu 2 je ještě bez této opravy.
- **Ostatní příkazy** (33 příkazů na začátku sezóny 2 a 4) se liší jen počtem odehraných výměn, ne délkou historie.
- **Čas otevření a Restore** roste s počtem sezón, viz oddíl 3. Tuto část řeší #2409.
- **Paměť při otevření** roste asi o 400 MiB za sezónu a po deseti sezónách dosáhla 4,8 GiB. Podle odhadu by limit 8 GiB překročila
  kolem 18. sezóny. Kontrola archivovaných losů držela najednou úplné žebříčky všech minulých sezón, po třech sezónách 108 žebříčků
  a 920 MiB živých objektů. Porovnává z nich přitom jen týden a otisk. Každý žebříček se teď načte a ověří stejně jako dřív
  a pak zůstane jen týden a otisk. Po třech sezónách klesla špička
  otevření z 1 915 na 1 610 MiB a paměť po otevření z 1 764 na 1 389 MiB (stejný stroj, stejná kariéra).
  Po deseti sezónách oprava změřená není. Zbytek růstu: pořadí Finals se ověřuje po čtyřech sezónách najednou, což je
  omezené, a seznam všech turnajů kariéry zabral po třech sezónách 48 MiB.

### Záruka

Obsah potvrzení minulých Finals se při této otázce už nedekóduje, jen se ověří adresář, který na něj ukazuje. Samotný záznam se
dál ověří při otevření, Restore, auditu a vždy, když se jeho obsah použije. První verze (`e3662eee`) si odpověď pamatovala
do dalšího načtení. Byla slabší a nic navíc nepřinesla, proto jsem ji odstranil.

## 6. Hustší uložení (`SQUASH_GEN2_DENSE_ARCHIVE=1`)

zlib vidí opakování jen v posledních 32 KiB. Týden přitom obsahuje čtyři úplné seznamy 1 040 hráčů (7,6 MB textu) a slot se
opakuje na mnohem větší vzdálenost. Vzorek z kariéry, podíl uloženého těla na textu a rychlost komprese:

| Záznam | zlib 6 (dnes) | rychlé xz (0) | husté xz | xz 6 |
|---|---:|---:|---:|---:|
| sportovní týden | 15,8 %, 53 MB/s | **3,9 %, 123 MB/s** | | 2,2 %, 4 MB/s |
| zápasový slot | 10,7 %, 86 MB/s | 9,6 %, 50 MB/s | **7,0 %, 8 MB/s** | 6,5 %, 4 MB/s |

Husté xz u slotů je změřené na menším vzorku. Tučné varianty se používají: týden rovnou při Save, ostatní texty od 64 KiB
na samostatném vlákně. Hotová těla se zapíšou hned po COMMIT některého dalšího Save v samostatné malé transakci.

- Otisk je nad textem, takže se nemění žádný root, hlavička ani zápasová historie. Čtečky xz přijímaly už dřív.
- Před výměnou se tělo rozbalí a ověří proti otisku. Ukončený proces, chyba i plný disk nechávají platné původní tělo
  a uložený Save neovlivní.
- Čekající texty jsou omezené na 4 kusy a 128 MiB. Co se nevejde, zůstane v zlib. Zavření kariéry rozdělané balení zahodí.
- Existující kariéru přebalí `tools/compact_gen2_history.py`, dá se přerušit a pustit znovu.
  Kariéru otevřenou jinde odmítne.
- Cena: rozbalení xz je zhruba dvakrát pomalejší než zlib a vlákno zaměstná další jádro.

**Párové měření na dvou celých sezónách** (run [51506870963](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51506870963), kód `48637359`,
v každém řádku stejný stroj, pořadí obrácené). Identita i otisk uloženého stavu jsou shodné (`cc70029f…`).

| Pořadí | obě sezóny zlib → husté | sezóna 2 | databáze | první otevření | Restore | špička stromu |
|---|---:|---:|---:|---:|---:|---:|
| husté, zlib | 1 944 → 2 101 s (+8 %) | 943 → 1 076 s | 1 562 → 962 MiB | 81 → 90 s | 40 → 65 s | 3 532 → 3 659 MiB |
| zlib, husté | 2 797 → 2 883 s (+3 %) | 1 372 → 1 461 s | 1 562 → 960 MiB | 121 → 136 s | 60 → 90 s | 3 533 → 3 657 MiB |

Databáze je o 38 % menší. Cena je vyšší, než naznačovala krátká měření: simulace o 3 až 8 % pomalejší, CPU celkem asi o polovinu vyšší,
Restore o 50 až 60 % pomalejší. **Během hraní proto husté uložení nedoporučuji zapínat jako výchozí.** Lepší použití je
`tools/compact_gen2_history.py` nad zavřenou kariérou: dvě sezóny zmenšil z 1 562 na 932 MiB za 11 až 15 minut na čtyřech vláknech
a kontroly po něm prošly. Zpomalení otevření a Restore zůstává i po něm (93 a 58 s proti 81 a 40 s).

Měření proběhlo na první verzi. Oprava po revizi mění jen okamžik zápisu a meze paměti.

**Nezávislá revize** našla dvě chyby první verze: při téměř plném disku nebo odmítnutém vlákně mohl kvůli volitelnému balení
selhat jinak platný Save. Obě jsou opravené v `e9057b50` spolu s limitem paměti a rychlým zavřením. Nové testy projdou
skutečným Save a Restore a po odebrání kteréhokoli z obou míst v runtime selžou.

**Opravená verze na skutečné kariéře** (6 týdnů sezóny 2, oba běhy současně na stejném stroji): stejný HEAD root `32a3e242…`.
Bez přepínače 161,1 s, CPU 167 s, špička 1 587 MiB, přírůstek databáze 77 MiB. S přepínačem 161,5 s, CPU 231 s, 1 761 MiB, 55 MiB
(o 29 % méně). 71 těl vyměněno, 41 přeskočeno, žádná chyba. Zápis hotových těl zabral dohromady 0,23 s, nejdéle 0,03 s.

## 7. Slepé uličky

- Vlastní hledání dlouhých shod před zlib (C++ prototyp): slot 9,2 %, týden 3,4 %. Oproti xz malý přínos a nový formát těla, zahozeno.
- xz přímo při Save i pro sloty: rychlé xz šetří jen desetinu, husté by Save zdrželo o vteřiny.
- Seznam hráčů ve slotu je z většinou (odhadem přes 90 %) shodný s předchozím slotem. Úspora napříč záznamy by znamenala nový formát slotu
  nebo závislost jednoho těla na druhém. Nechávám jako návrh.

## 8. Omezení a doporučení

- Místní běh ve vývojovém stroji byl dvakrát násilně ukončen a navázal. Jednou zbyl provedený, ale neuložený příkaz a uložil se po obnově.
  Jeho časy nepoužívám, protože vedle něj běžely jiné úlohy.
- 25 sezón nebylo odehráno. Větší riziko než simulace je dnes doba otevření.
- Další krok s největším přínosem pro velikost i čtení: slot bez opakovaného seznamu hráčů a týden s jedním seznamem místo čtyř,
  jako verzovaný formát jen pro nové kariéry. To je změna uloženého formátu a potřebuje souhlas Radima.
