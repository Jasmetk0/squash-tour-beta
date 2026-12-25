# Kariéry 25 a 20 sezón: výsledky (24. až 25. 12. 2026)

Plán, pojistky a význam polí: [GEN2_LONG_CAREERS_PLAN_20261224.md](GEN2_LONG_CAREERS_PLAN_20261224.md).

## Stav

| Běh | Strom | Výsledek |
|---|---|---|
| [51655264650](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51655264650) | `379301063` (celá regrese při spuštění zelená) | **neúplný:** obě kariéry skončily ve 14. sezóně na stejné chybě enginu |
| [51681204020](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51681204020) | `9883eee24` (`buuk` + oprava z [#2420](https://github.com/Jasmetk0/squash-tour-beta/pull/2420)) | **neúplný:** oprava pomohla, obě kariéry dohrály 18 sezón a v 19. skončily, protože na jeden turnaj nebylo dost hráčů |

**Závěr:** 18 z 25, respektive 20 plánovaných sezón je ověřených. Ani jeden cíl nebyl splněn, nástroj proto správně hlásí `INCOMPLETE`.

## Druhý běh: 18 sezón

Čas je kariéra A / B, každá na jiném stroji GitHubu. Každá sezóna má 76 turnajů a 5 258 zápasů, žádný turnaj nezůstal bez losu.

| Sezóna | Čas (s) | s na 1 000 zápasů | Paměť hl. procesu (MiB) | Špička stromu (MiB) | WAL (MiB) | Databáze (MiB) | KiB na zápas | Hrající hráči | Aktivní | Věk první stovky | Kořen |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 534 / 539 | 101,6 / 102,5 | 2742 | 3735 | 8,8 | 812 | 140 | 490 | 1022 | 29,8 | `930f3647` |
| 2 | 565 / 580 | 107,4 / 110,3 | 3220 | 4444 | 10,0 | 1562 | 146 | 502 | 1016 | 30,8 | `cc70029f` |
| 3 | 567 / 591 | 107,9 / 112,4 | 3385 | 4515 | 10,0 | 2317 | 147 | 507 | 1008 | 31,8 | `056ff07f` |
| 4 | 585 / 618 | 111,3 / 117,5 | 3451 | 4634 | 10,0 | 3068 | 146 | 505 | 1002 | 33,1 | `5fd13d50` |
| 5 | 609 / 617 | 115,8 / 117,3 | 3538 | 4645 | 10,5 | 3826 | 147 | 505 | 993 | 34,3 | `545fe78d` |
| 6 | 602 / 625 | 114,6 / 118,9 | 3588 | 4725 | 11,1 | 4586 | 148 | 490 | 984 | 35,3 | `d2fe2513` |
| 7 | 597 / 620 | 113,5 / 117,9 | 3595 | 4756 | 11,5 | 5344 | 148 | 503 | 974 | 35,9 | `160f7660` |
| 8 | 603 / 632 | 114,7 / 120,2 | 3641 | 4742 | 11,8 | 6099 | 147 | 488 | 969 | 37,0 | `03afcf64` |
| 9 | 617 / 625 | 117,4 / 118,9 | 3674 | 4806 | 12,1 | 6857 | 148 | 499 | 964 | 38,0 | `4964a623` |
| 10 | 619 / 614 | 117,7 / 116,7 | 3652 | 4790 | 12,4 | 7615 | 148 | 499 | 958 | 38,8 | `85c4c6b7` |
| 11 | 610 / 597 | 116,0 / 113,6 | 3653 | 4786 | 12,7 | 8363 | 146 | 516 | 922 | 39,8 | `c3b5fc54` |
| 12 | 619 / 610 | 117,8 / 116,0 | 3647 | 4789 | 12,9 | 9109 | 145 | 527 | 885 | 40,7 | `37ec64a0` |
| 13 | 605 / 628 | 115,1 / 119,4 | 3654 | 4789 | 13,0 | 9846 | 144 | 492 | 860 | 41,3 | `964d81a6` |
| 14 | 600 / 633 | 114,1 / 120,4 | 3655 | 4772 | 13,2 | 10581 | 143 | 524 | 832 | 41,9 | `b80643ef` |
| 15 | 615 / 628 | 116,9 / 119,5 | 3655 | 4783 | 13,2 | 11311 | 142 | 527 | 754 | 41,5 | `a655ce51` |
| 16 | 605 / 606 | 115,0 / 115,3 | 3663 | 4754 | 13,4 | 12038 | 142 | 517 | 729 | 41,8 | `c00de5a8` |
| 17 | 609 / 617 | 115,8 / 117,4 | 3659 | 4822 | 13,4 | 12766 | 142 | 523 | 692 | 42,0 | `de135e70` |
| 18 | 597 / 625 | 113,5 / 118,8 | 3670 | 4771 | 13,5 | 13491 | 141 | 520 | 659 | 42,5 | `ba4e0f16` |

- **Shoda:** A a B mají po všech 18 sezónách stejné kořeny i týdenní žebříčky. Sezóny 1 až 13 sedí i s prvním během na kódu bez opravy, 1 až 10
  s desetisezónním testem. Oprava #2420 tedy sezóny, kterých se netýká, nezměnila.
- **Paměť** od 7. sezóny neroste, nejvyšší špička celého stromu je 4 822 MiB z povolených 8 192.
- **Čas na zápas** je mezi 2. a 18. sezónou vyšší o 6 % v A a o 8 % v B, od 10. sezóny už neroste.
- **Databáze** roste rovnoměrně o 725 až 760 MiB za sezónu, po 18 sezónách má 13,2 GiB. WAL nejvýš 13,5 MiB.
- **Zátěž neklesla:** aktivních hráčů ubylo z 1 022 na 659, počet zápasů je ale pořád stejný. Čísla pozdních sezón tedy nejsou vylepšená menší zátěží.

### Kontrola kariéry B po 18 sezónách

| Operace | Po 13 sezónách | Po 18 sezónách | Špička paměti po 18 |
|---|---:|---:|---:|
| Studené otevření | 690 s | 895 s | 2 381 MiB |
| Audit posledního stavu | 133 s | 179 s | 2 328 MiB |
| Restore na verzi před Finals poslední sezóny | 203 s | 345 s | 2 806 MiB |
| Otevření po Restore ve stejném procesu | 7 s | 14 s | 2 028 MiB |
| Studené otevření obnovené kariéry | 572 s | 877 s | 2 459 MiB |

Obě kontroly běžely na různých strojích, porovnání je proto orientační.

Po Restore dohraná část 18. sezóny má všech 7 týdenních žebříčků i populaci stejné jako původní.
**Otevření je hlavní slabina dlouhé kariéry:** po 18 sezónách trvá 15 minut a roste s délkou kariéry. Tento strom neobsahuje zrychlení z #2418.

### Proč se 19. sezóna zastavila

Po 68 losech a 4 448 zápasech 19. sezóny odmítl engine další los: `Reviewed WC field position is outside the actual frozen field`.

- Referenční sezóna FAX přiděluje divoké karty podle pevných pozic v pořadí přihlášených (`native_fax_v03_season.py`), včetně náhradníků. Přihlášených
  do tohoto turnaje bylo méně než nejvyšší z těchto pozic. Který turnaj to byl a kolik hráčů chybělo, záznam běhu neobsahuje.
- Není to chyba paměti, historie ani opravy #2420. Engine to odmítá záměrně, bez náhradního pravidla („no fallback is inferred“).
- Je to důsledek ubývající populace: nikdo nový nepřichází a zbylo 659 aktivních hráčů. V kariéře s příchodem nových hráčů by to nastat nemělo, ověřené to není.
- **Přesto je to mezera pro skutečné kariéry:** Master u divokých karet připouští, že nevyužitá zůstane volná, a v simulaci je má přidělovat
  turnajová AI. Zjednodušené pevné pozice to neumí a málo přihlášených kariéru zastaví. Pravidlo jsem neměnil, je to sportovní rozhodnutí.

**Doporučení:** dlouhý test dál neopakovat na této populaci. Nedostatek přihlášených vyřešit v etapě generační obměny a potom pustit 25 sezón znovu.

## Nalezená chyba v prvním běhu

Finals 14. sezóny dostaly podle Race hráče, který mezitím ve 46 letech ukončil kariéru. První zápas ho odmítl
(`Retired player cannot play`) a kariéra nešla dohrát. Nejde o shodu ve skupině ani o paměť, disk či čas. Příčina, oprava a kompatibilita
uložených kariér jsou v [Draft PR #2420](https://github.com/Jasmetk0/squash-tour-beta/pull/2420).

## Naměřeno v prvním běhu, sezóny 1 až 13

Každá sezóna má 76 turnajů a 5 258 zápasů. Žádný turnaj nezůstal bez losu. Čas je kariéra A / B, každá na jiném stroji GitHubu.

| Sezóna | Čas (s) | s na 1 000 zápasů | Paměť hl. procesu (MiB) | Špička stromu (MiB) | WAL (MiB) | Databáze (MiB) | KiB na zápas | Zápasy | Hrající hráči | Aktivní | Věk první stovky | Kořen |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 554 / 522 | 105,4 / 99,4 | 2709 | 3732 | 8,8 | 812 | 140 | 5258 | 490 | 1022 | 29,8 | `930f3647` |
| 2 | 586 / 575 | 111,4 / 109,3 | 3210 | 4414 | 10,0 | 1562 | 146 | 5258 | 502 | 1016 | 30,8 | `cc70029f` |
| 3 | 597 / 565 | 113,5 / 107,4 | 3365 | 4505 | 10,0 | 2316 | 147 | 5258 | 507 | 1008 | 31,8 | `056ff07f` |
| 4 | 603 / 560 | 114,7 / 106,5 | 3463 | 4604 | 10,0 | 3068 | 146 | 5258 | 505 | 1002 | 33,1 | `5fd13d50` |
| 5 | 624 / 570 | 118,7 / 108,4 | 3527 | 4659 | 10,5 | 3825 | 147 | 5258 | 505 | 993 | 34,3 | `545fe78d` |
| 6 | 619 / 572 | 117,7 / 108,8 | 3592 | 4757 | 11,1 | 4585 | 148 | 5258 | 490 | 984 | 35,3 | `d2fe2513` |
| 7 | 634 / 573 | 120,6 / 108,9 | 3605 | 4771 | 11,5 | 5343 | 148 | 5258 | 503 | 974 | 35,9 | `160f7660` |
| 8 | 644 / 574 | 122,5 / 109,1 | 3651 | 4773 | 11,8 | 6098 | 147 | 5258 | 488 | 969 | 37,0 | `03afcf64` |
| 9 | 624 / 576 | 118,7 / 109,6 | 3684 | 4784 | 12,1 | 6857 | 148 | 5258 | 499 | 964 | 38,0 | `4964a623` |
| 10 | 636 / 578 | 121,0 / 110,0 | 3662 | 4838 | 12,4 | 7614 | 148 | 5258 | 499 | 958 | 38,8 | `85c4c6b7` |
| 11 | 635 / 581 | 120,7 / 110,5 | 3660 | 4805 | 12,7 | 8362 | 146 | 5258 | 516 | 922 | 39,8 | `c3b5fc54` |
| 12 | 623 / 623 | 118,5 / 118,5 | 3654 | 4817 | 12,9 | 9109 | 145 | 5258 | 527 | 885 | 40,7 | `37ec64a0` |
| 13 | 629 / 636 | 119,6 / 120,9 | 3657 | 4816 | 13,0 | 9846 | 144 | 5258 | 492 | 860 | 41,3 | `964d81a6` |

- **Shoda:** A a B mají po všech 13 sezónách stejné kořeny i týdenní žebříčky, sezóny 1 až 10 i proti
  [desetisezónnímu testu](GEN2_JOINT_TEN_SEASONS_HEADS_20261224.json).
- **Paměť** od 7. sezóny neroste, špička celého stromu byla 4 838 MiB z povolených 8 192.
- **Databáze** roste rovnoměrně, asi o 750 MiB za sezónu. WAL dosáhl nejvýš 13 MiB.
- **Čas** na zápas je mezi 2. a 13. sezónou vyšší o 7 % v A a o 11 % v B. Počet zápasů je zatím stejný, ubývající populace ho nesnížila.

## Kontrola kariéry B po 13 sezónách (první běh)

Nástroj kontroluje poslední dokončenou sezónu, proto kontrola proběhla i po zastavení.

| Operace | Čas | Špička paměti hl. procesu |
|---|---:|---:|
| Studené otevření | 690 s | 2 456 MiB |
| Audit posledního stavu | 133 s | 2 395 MiB |
| Restore na verzi před Finals 13. sezóny | 203 s | 2 875 MiB |
| Otevření po Restore ve stejném procesu | 7 s | 1 916 MiB |
| Studené otevření obnovené kariéry | 572 s | 2 439 MiB |

Kariéra dohraná po Restore do konce sezóny má všech 7 týdenních žebříčků i populaci stejné jako původní.
Otevření trvá i nadále nejdéle, protože znovu ověřuje všechna minulá Finals. Řeší to samostatné vlákno (#2418).

## Omezení

Testovací kariéra nemá příchod nových hráčů a stárne. Více než 18 sezón ověřených není. Úplný Replay, Windows a hraní s vypnutými přepínači tento test nepokrývá.
