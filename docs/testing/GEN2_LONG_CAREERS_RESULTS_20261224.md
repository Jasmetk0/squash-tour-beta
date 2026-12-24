# Kariéry 25 a 20 sezón: výsledky (24. až 25. 12. 2026)

Plán, pojistky a význam polí: [GEN2_LONG_CAREERS_PLAN_20261224.md](GEN2_LONG_CAREERS_PLAN_20261224.md).

## Stav

| Běh | Strom | Výsledek |
|---|---|---|
| [51655264650](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51655264650) | `379301063` (celá regrese při spuštění zelená) | **neúplný:** obě kariéry skončily ve 14. sezóně na stejné chybě enginu |
| [51681204020](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51681204020) | `9883eee24` (`buuk` + oprava z [#2420](https://github.com/Jasmetk0/squash-tour-beta/pull/2420)) | běží od 23:49, konec odhadem kolem 5:00 |

## Nalezená chyba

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

## Kontrola kariéry B po 13 sezónách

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

Testovací kariéra nemá příchod nových hráčů a stárne. Úplný Replay, Windows a hraní s vypnutými přepínači tento test nepokrývá.
