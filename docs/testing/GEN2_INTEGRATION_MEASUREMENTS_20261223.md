# Měření společného kandidáta Generation II, 23. prosince 2026

PR #2399, běh GitHub Actions 51404162546, nástroj `tools/measure_gen2_integration.py`. Kandidát `97c254622` má stejný
`src/` jako konečný commit PR. A je #2388 (`f932444ad`).

FAX, 1 040 hráčů, 61 týdnů, 76 turnajů za sezónu, stejný seed. Kariéry běžely po jedné. Srovnávat se dají jen sloupce
ze stejného stroje. Každá varianta běžela na každém stroji jednou, rozptyl tedy změřený není. Strom procesů se měří
vzorkováním, proto může vyjít o málo nižší než hlavní proces.

## A, B, C: přípravná S0 a celá S1

A = #2388, B = kandidát bez přepínačů, C = kandidát s kombinací z `GEN2_INTEGRATION_CANDIDATE_2026_12_23.md`, oddíl 2.
Týdenní RNG v1, protože #2388 v2 nemá. Stroj 2 měřil v opačném pořadí.

| | stroj 1, A | stroj 1, B | stroj 1, C | stroj 2, C | stroj 2, B | stroj 2, A |
|---|---:|---:|---:|---:|---:|---:|
| Commit | f932444ad | 97c254622 | 97c254622 | 97c254622 | 97c254622 | f932444ad |
| Sezóny s turnaji, zápasy | 1, 5258 | 1, 5258 | 1, 5258 | 1, 5258 | 1, 5258 | 1, 5258 |
| Celý proces, wall s | 2 015,7 | 1 291,5 | 960,4 | 1 324,7 | 1 830,8 | 2 751,3 |
| CPU s | 2 011,4 | 1 295,8 | 961,6 | 1 324,6 | 1 827,1 | 2 731,9 |
| Přípravná S0, wall s | 65,3 | 41,2 | 37,1 | 53,2 | 63,6 | 88,6 |
| S1, wall s | 1 940,1 | 1 240,6 | 913,4 | 1 256,4 | 1 753,8 | 2 647,4 |
| Preview s | 639,5 | 371,3 | 301,0 | 413,8 | 524,3 | 871,3 |
| Execute s | 1 195,0 | 741,7 | 480,1 | 663,3 | 1 056,7 | 1 629,7 |
| Save s | 95,1 | 94,3 | 93,3 | 125,3 | 129,8 | 129,6 |
| Sloty se zápasy s | 880,6 | 601,6 | 536,9 | 743,5 | 861,9 | 1 206,0 |
| Přihlášky, losy, admission Finals s | 524,7 | 384,3 | 171,9 | 239,3 | 545,5 | 707,4 |
| Přechody týdnů s | 340,8 | 160,0 | 122,4 | 163,9 | 223,6 | 466,4 |
| Potvrzení výsledků s | 181,1 | 59,7 | 41,6 | 53,4 | 77,3 | 247,2 |
| Přechody sezón s | 2,5 | 1,7 | 1,6 | 2,2 | 2,5 | 3,6 |
| Špička RAM, hlavní proces MiB | 7966 | 5885 | 2997 | 2983 | 5882 | 7971 |
| Špička RAM, strom MiB | 7965 | 5880 | 2959 | 2947 | 5877 | 7971 |
| SQLite MiB | 846,8 | 846,8 | 846,8 | 846,8 | 846,8 | 846,8 |
| Špička WAL MiB | 9,2 | 9,2 | 9,2 | 9,2 | 9,2 | 9,2 |
| Cold Reopen s | 78,2 | 50,7 | 44,5 | 60,2 | 67,3 | 109,2 |
| Audit s | 17,8 | 9,6 | 9,3 | 9,3 | 9,4 | 17,4 |
| RAM při otevření MiB | 1159 | 1408 | 1387 | 1384 | 1401 | 1158 |
| Restore s | 35,9 | 25,8 | 16,5 | 20,8 | 32,8 | 45,8 |
| Otevření po Restore s | 16,3 | 11,5 | 9,2 | 11,6 | 14,3 | 19,9 |
| RAM při Restore MiB | 1145 | 1381 | 1353 | 1335 | 1358 | 1146 |
| Uložená identita | f9a01b360aa3 | f9a01b360aa3 | f9a01b360aa3 | f9a01b360aa3 | f9a01b360aa3 | f9a01b360aa3 |
| Sportovní otisk | 4660f7668618 | 4660f7668618 | 4660f7668618 | 4660f7668618 | 4660f7668618 | 4660f7668618 |
| Kořen po otevření | d0b6156ca9e3 | d0b6156ca9e3 | d0b6156ca9e3 | d0b6156ca9e3 | d0b6156ca9e3 | d0b6156ca9e3 |
| Kořen po Restore | 5720cbbea78c | 5720cbbea78c | 5720cbbea78c | 5720cbbea78c | 5720cbbea78c | 5720cbbea78c |

Všech šest kariér má stejnou uloženou identitu, sport i stav po Restore. A má na obou strojích špičku těsně pod 8 GiB.

## Přihlášky v1 a v2 a delší kariéry

Vždy kombinace C a týdenní RNG v2. E1 a E2 běžely na jednom stroji se sjednocenou identitou kariéry, L1 a L2 každá na
svém. L1 opakuje kariéru E1 a vyšla stejně. E1 a E2 mají stejný sport, uložená data se liší záměrně formátem přihlášek.

| | E1: v1 | E2: v2 | L1: v1 | L2: v2, tři sezóny |
|---|---:|---:|---:|---:|
| Commit | 97c254622 | 97c254622 | 97c254622 | 97c254622 |
| Sezóny s turnaji, zápasy | 2, 10516 | 2, 10516 | 2, 10516 | 3, 15774 |
| Celý proces, wall s | 2 767,4 | 2 398,9 | 3 068,3 | 2 779,8 |
| CPU s | 2 753,9 | 2 389,6 | 3 069,9 | 2 768,8 |
| Přípravná S0, wall s | 50,7 | 49,3 | 54,3 | 38,3 |
| S1, wall s | 1 205,4 | 1 109,9 | 1 343,5 | 862,4 |
| Preview s | 923,6 | 690,0 | 1 032,0 | 822,9 |
| Execute s | 1 325,7 | 1 267,8 | 1 495,0 | 1 460,2 |
| Save s | 275,3 | 243,4 | 271,5 | 278,4 |
| Sloty se zápasy s | 1 461,9 | 1 476,0 | 1 625,2 | 1 696,1 |
| Přihlášky, losy, admission Finals s | 646,1 | 309,2 | 719,8 | 363,2 |
| Přechody týdnů s | 309,0 | 307,9 | 334,3 | 365,7 |
| Potvrzení výsledků s | 103,9 | 104,5 | 115,3 | 132,4 |
| Přechody sezón s | 3,8 | 3,8 | 4,1 | 4,1 |
| Špička RAM, hlavní proces MiB | 3891 | 3424 | 3886 | 3483 |
| Špička RAM, strom MiB | 3875 | 3411 | 3874 | 3473 |
| SQLite MiB | 1 806,1 | 1 478,1 | 1 806,1 | 2 190,7 |
| Špička WAL MiB | 10,0 | 9,0 | 10,0 | 9,6 |
| Cold Reopen s | 131,1 | 107,3 | 142,4 | 128,0 |
| Audit s | 21,7 | 21,8 | 18,3 | 28,5 |
| RAM při otevření MiB | 1625 | 1619 | 1621 | 1916 |
| Restore s | 74,9 | 49,1 | 71,3 | 59,9 |
| Otevření po Restore s | 84,7 | 62,4 | 88,1 | 91,0 |
| RAM při Restore MiB | 2002 | 2000 | 1984 | 2199 |
| Uložená identita | e4b30100d405 | 9ca219b2f5f8 | e4b30100d405 | c6433997b8e6 |
| Sportovní otisk | 730731606ebd | 730731606ebd | 730731606ebd | 7b8ed693d18e |
| Kořen po otevření | 49238d99c340 | 48f2620c1ef4 | 49238d99c340 | 5dca6acbbd05 |
| Kořen po Restore | cb26a47d1d41 | c44c6e403b2e | cb26a47d1d41 | 10ab38556487 |

## Úplný Replay

Samostatný proces od začátku kariéry, bez audit anchoru, všechny přepínače vypnuté. Zápasy, výběr hráčů i kontroly počítá
referenční kód v Pythonu. U dvou delších kariér byl zapnutý kompilovaný kanonický zápis, zcela bez něj běžel jen Replay C.

| Kariéra | Příkazy | Zápis | wall s | CPU s | Špička procesu MiB | Špička stromu MiB |
|---|---:|---|---:|---:|---:|---:|
| C, stroj 1 | 634 z 634 | referenční v Pythonu | 2 063,4 | 2 062,3 | 5927 | 5958 |
| L1 | 1201 z 1201 | kompilovaný | 4 312,8 | 4 297,8 | 6666 | 6691 |
| L2 | 1768 z 1768 | kompilovaný | 3 423,0 | 3 425,9 | 6442 | 6466 |

## Doplněk: `FINALS_DIRECT_EVENTS`

Přepínač není v kombinaci C, protože odkládá část validace při otevření. Na hotové kariéře C jsem s ním navíc změřil
Cold Reopen: 17,5 místo 44,5 s na stroji 1 a 20,9 místo 60,2 s na stroji 2, špička 931 místo 1 387 MiB na stroji 1.
Kořen kariéry je stejný. Čas samotného Restore se nezměnil. O povolení rozhoduje Radim.

## Co z měření neplyne

- Chování po více než třech sezónách.
- Rychlost na Windows a na referenčním počítači se 4 jádry a 8 GB RAM.
- Přínos jednotlivých přepínačů zvlášť. Kombinace C byla měřená jen jako celek.
- Přepínače mimo kombinaci C.
