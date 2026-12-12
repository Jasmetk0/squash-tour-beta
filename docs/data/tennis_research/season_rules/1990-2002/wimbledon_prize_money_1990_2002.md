# Wimbledon — mužská dvouhra: nominální sazby 1990–2002
D: AELTC, [Wimbledon Compendium 2019, tištěné i PDF strany 308–310](https://www.wimbledon.com/pdf/TheWimbledon_Compendium_2019.pdf#page=308). Vizuální ověření všech tří stran 2026-12-06. Přepsána číselná historická data, nikoli próza. FIN15-01 v [financial_commitment_audit.md](financial_commitment_audit.md). Měna GBP, nominální hodnoty, žádná konverze ani inflační úprava. Sazby za dosažené kolo na hráče, ne součet všech předchozích kol ani skutečné účetní platby. N zvláštní pravidla LL/Q postupujících, WO, retirement, zdanění a individuální výjimky. Žádný import ani implementace.

## Hlavní los (104 sazeb)
| Rok | W | F | SF | QF | R16 | R32 | R64 | R128 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1990 | 230000 | 115000 | 57500 | 29900 | 16100 | 9310 | 5635 | 3450 |
| 1991 | 240000 | 120000 | 60000 | 31200 | 16800 | 9715 | 5880 | 3600 |
| 1992 | 265000 | 132500 | 66250 | 34450 | 18550 | 10730 | 6490 | 3975 |
| 1993 | 305000 | 152500 | 76250 | 39650 | 21350 | 12350 | 7470 | 4575 |
| 1994 | 345000 | 172500 | 86250 | 44850 | 24150 | 13970 | 8450 | 5175 |
| 1995 | 365000 | 182500 | 91250 | 47450 | 25550 | 14780 | 8940 | 5475 |
| 1996 | 392500 | 196250 | 98125 | 51025 | 27475 | 15900 | 9615 | 5885 |
| 1997 | 415000 | 207500 | 103750 | 53925 | 29050 | 16810 | 10165 | 6225 |
| 1998 | 435000 | 217500 | 108750 | 56550 | 30450 | 17610 | 10660 | 6530 |
| 1999 | 455000 | 227500 | 113750 | 59150 | 31850 | 18420 | 11150 | 6830 |
| 2000 | 477500 | 238750 | 119380 | 62080 | 33420 | 19330 | 11700 | 7160 |
| 2001 | 500000 | 250000 | 125000 | 65000 | 35000 | 20250 | 12250 | 7500 |
| 2002 | 525000 | 262500 | 131250 | 68250 | 36750 | 21260 | 12860 | 7880 |

## Kvalifikace (39 sazeb)
| Rok | QR3 | QR2 | QR1 |
|---|---:|---:|---:|
| 1990 | 2300 | 1150 | 575 |
| 1991 | 2400 | 1200 | 600 |
| 1992 | 2650 | 1325 | 660 |
| 1993 | 3050 | 1525 | 760 |
| 1994 | 3450 | 1725 | 860 |
| 1995 | 3650 | 1825 | 910 |
| 1996 | 3925 | 1960 | 980 |
| 1997 | 3952 | 1976 | 988 |
| 1998 | 4140 | 2070 | 1035 |
| 1999 | 4330 | 2170 | 1080 |
| 2000 | 4550 | 2270 | 1140 |
| 2001 | 4760 | 2380 | 1190 |
| 2002 | 5000 | 2500 | 1250 |

QR označuje konečné kolo vyřazeného, nikoli bonus za postup; viz struktura kvalifikace v [grand_slam_format_audit.md](grand_slam_format_audit.md). Výklad, že postupující do MD nepřičítá všechny Q sazby, je pracovní O, přesná dobová platební norma N.

## Analytická kontrola součtů (O, nikoli skutečný fond)
Při plném MD128 a výplatě po konečném kole jsou počty 1 W, 1 F, 2 SF, 4 QF, 8 R16, 16 R32, 32 R64, 64 R128. Při Q128/16 a jedné sazbě za konečnou prohru je 16 QR3, 32 QR2, 64 QR1. Q geometrie pro všechna léta samostatně neověřena; uvedené výpočty jsou podmíněné, nikoli historické skutečné fondy. Pro LL může být relevantní jiný režim; zde bez korekce.
| Rok | Model MD128 | Model Q128/16 |
|---|---:|---:|
| 1990 | 1258480 | 110400 |
| 1991 | 1313200 | 115200 |
| 1992 | 1449960 | 127040 |
| 1993 | 1668840 | 146240 |
| 1994 | 1887720 | 165440 |
| 1995 | 1997160 | 175040 |
| 1996 | 2147620 | 188240 |
| 1997 | 2270740 | 189696 |
| 1998 | 2380600 | 198720 |
| 1999 | 2490040 | 207840 |
| 2000 | 2612610 | 218400 |
| 2001 | 2736000 | 228480 |
| 2002 | 2873000 | 240000 |

O 2002 MD model 2873000 GBP, Q model 240000 GBP; tyto částky nepředstavují celkový turnajový fond 8,825,320 GBP uvedený AELTC pro všechny soutěže (FIN15-02). Nelze jejich rozdíl vydávat za deblový fond nebo náklady. O mužský vítěz 1990→2002 nárůst 128.26 %, nominálně. Sazby 2000 s drobným zaokrouhlením (např. SF119380, QF62080) zachovány přesně podle pramene, nikoli dopočtené z procent.

## Nezávislý přepočet z uložených sazeb, 12. 12. 2026

Zkontrolováno všech 104 sazeb Main a 39 sazeb Q z tabulek výše. V každém roce byl řádek přiřazen podle roku, znovu převážen počty poražených a v Main doplněn vítěz. Sedí všech 26 ročních součtů. Kontrola ověřuje aritmetiku, původní stránky nebyly znovu přepsány.

**Kvalifikace.** Při Q128 a šestnácti postupech lze pro každé kolo spočítat samostatný náklad 16 × QR3, 32 × QR2 a 64 × QR1. Shodné trojice vycházejí jen v letech 1990, 1991, 1997, 1998, 2001 a 2002. V dalších sedmi ročnících se alespoň dvě částky liší. Například v roce 1999 vychází 69 280, 69 440 a 69 120 GBP. Trojnásobek první částky sice vrátí správný součet, ale skryje obě odchylky. Kontrolovat všechny tři sazby i při správném součtu. U každé edice ještě záleží na skutečné geometrii a zacházení s LL.

**Hlavní soutěž.** [Washington Post, archiv 24. 6. 1991](https://www.washingtonpost.com/archive/sports/1991/06/24/naturals-on-grass-remain-front-runners-at-wimbledon/b2603d57-1882-4eae-80ce-fa58323c9470/) zveřejnil přibližné přepočty mužských odměn za oba roky. Pro každý rok se nejprve vydělí novinový údaj pro vítěze librovou sazbou vítěze. Beze změny poměru se ověří všech sedm zbývajících sazeb, včetně první prohry. Odchylka je novinový údaj minus přepočet.

| Ročník | USD za GBP podle vítěze | Největší absolutní odchylka na osobu | Odchylka celého Main po převážení |
|---|---:|---:|---:|
| [1990](https://github.com/Jasmetk0/squash-tour-beta/blob/c40e4d6713929bf1a2e2462743706dae6aa66844/docs/data/tennis_research/seasons/1990/profiles/grand_slam_wimbledon.md) | 1,65 | 0,75 USD | 0 USD |
| [1991](https://github.com/Jasmetk0/squash-tour-beta/blob/1235305f3b4beccc7022dad00e63e7cd5a20a6e7/docs/data/tennis_research/seasons/1991/profiles/grand_slam_wimbledon.md) | 1,70 | 0,50 USD | −8 USD |

V roce 1990 se odchylky u R32, R64 a R128 navzájem vyruší. Nulový rozdíl v součtu tedy nestačí ani zde. Přehled výslovně rozlišuje výplatu v librách a přibližný údaj v dolarech. Není z něj doložen způsob úhrady kvalifikace.
