# Residual audit queue · další práce

23.12. 2026, audit head 6545add6cd46582f9cf5b89d52aea856b221eacf. První **tematický průchod všemi 36 kapitolami i preambulí** je nyní pokryt; NE kompletní atomizace nebo audit všech requirementů. V původních osmi kapitolách je atomizace úplná, 19 detailních kapitol §4–6 a §12–27 má výřezy. §28–36 z velké části alias/provenance/governance. MA 6147 / E5597, U B1 C1 (závěrečný checkpoint, pododdíly dole jsou historické snapshoty, přesné aktuální U v příslušných chapter souborech). Žádné procento celé specifikace.

## Postup (doporučení auditora)

1. Priorita: §4→6→13→15→16→17→18→14→26, propojení ordinary native Admin FAX/ATP, field/lock/points/history, generické vs nativní authority. Při nejbližším průchodu §4 porovnat každý dosud neadresovaný substantive lokátor s existujícím ID, nepřidávat duplicitu. Poté zbývající U podle konkrétního důkazu. Zapsat i již prověřený lokátor, který je opakováním, metodikou či příkladem a nemá vlastní MA. Tím lze postupně uzavírat denominátory po kapitolách.
2. P0/P1 nezávislé Save/Restore/Fork, determinism, memory/capacity, native Admin play-through. Aktuální experimenty #2391–2394 jsou vlastní piny; statická shoda, přítomnost testu, zelená CI, původní autorova zpráva a nový reprodukovaný důkaz nejsou totéž. 
3. Následně hráči/populace/lifecycle, společné sportovní stavy, records/minimální Admin replay, financial level/entry discipline. Otevřená empirická kalibrace dle D08 a rozšířený Viewer/Forecast/team/Prize FX mimo gate se evidují, ale nesmí překrýt funkční blokery.
4. Výsledek každé dávky: přepočítat ID, doložit nový nebo přehodnocený status, lokátor, důkazy a nezávislý assessment B/C. Nezvyšovat verified bez přesného důkazu. Ukončit chapter denominator až po kontrole všech vět, cross-reference a novějšího scope.

## Mechanický přehled pro řízení práce

Pořadí tabulky je priorita, nikoli hodnota completeness. U sloupce jsou počet již zapsaných NOT YET AUDITED v dané kapitole. Neadresované řádky jsou pouze **orientační fronta pro kontrolu lokátorů**: neprázdné řádky M mimo nadpisy a separátory neuvedené v numerických buňkách MA dané kapitoly (včetně cross-references/prose/examples). Mohou být pokryty MA jiné kapitoly, aliasem nebo být bez nezávislého pravidla. U kompletních kapitol neznamená neadresovaný řádek automaticky chybějící inventuru. Hodnoty se mění s prací; source text a evidence ledger mají přednost.

| Kapitola | Atomizace | MA | U B | U C | Neadresované řádky | Další volné ID |
|---|---|---:|---:|---:|---:|---|
| [§4](chapter_04.md) | partial/alias | 368 | 1 | 1 | 13 (vysvětleno) | MA-04-0369 |
| [§6](chapter_06.md) | partial/alias | 266 | 0 | 0 | 0* | MA-06-0267 |
| [§13](chapter_13.md) | partial/alias | 251 | 0 | 0 | 0* | MA-13-0252 |
| [§15](chapter_15.md) | partial/alias | 336 | 0 | 0 | 0* | MA-15-0337 |
| [§16](chapter_16.md) | partial/alias | 130 | 0 | 0 | 0* | MA-16-0131 |
| [§17](chapter_17.md) | partial/alias | 315 | 0 | 0 | 0* | MA-17-0316 |
| [§18](chapter_18.md) | partial/alias | 148 | 0 | 0 | 0* | MA-18-0149 |
| [§14](chapter_14.md) | partial/alias | 77 | 0 | 0 | 0* | MA-14-0078 |
| [§26](chapter_26.md) | partial/alias | 132 | 0 | 0 | 0* | MA-26-0133 |
| [§3](chapter_03.md) | atomized | 480 | 0 | 0 | 0 | MA-03-0481 |
| [§7](chapter_07.md) | atomized | 349 | 0 | 0 | 0 | MA-07-0350 |
| [§8](chapter_08.md) | atomized | 87 | 0 | 0 | 0 | MA-08-0088 |
| [§24](chapter_24.md) | partial/alias | 68 | 0 | 0 | 0* | MA-24-0069 |
| [§25](chapter_25.md) | partial/alias | 148 | 0 | 0 | 0* | MA-25-0149 |
| [§9](chapter_09.md) | atomized | 542 | 0 | 0 | 0 | MA-09-0543 |
| [§10](chapter_10.md) | atomized | 273 | 0 | 0 | 3 | MA-10-0274 |
| [§11](chapter_11.md) | atomized | 919 | 0 | 0 | 4 | MA-11-0920 |
| [§12](chapter_12.md) | partial/alias | 45 | 0 | 0 | 0 | MA-12-0046 |
| [§5](chapter_05.md) | partial/alias | 150 | 0 | 0 | 0* | MA-05-0151 |
| [§21](chapter_21.md) | partial/alias | 73 | 0 | 0 | 0* | MA-21-0074 |
| [§19](chapter_19.md) | partial/alias | 65 | 0 | 0 | 0* | MA-19-0066 |
| [§20](chapter_20.md) | partial/alias | 20 | 0 | 0 | 0* | MA-20-0021 |
| [§27](chapter_27.md) | partial/alias | 288 | 0 | 0 | 0* | MA-27-0289 |
| [§1](chapter_01.md) | atomized | 93 | 0 | 0 | 0* | MA-01-0094 |
| [§2](chapter_02.md) | atomized | 218 | 0 | 0 | 0 | MA-02-0219 |
| [§23](chapter_23.md) | partial/alias | 106 | 0 | 0 | 0* | MA-23-0107 |
| [§22](chapter_22.md) | partial/alias | 169 | 0 | 0 | 0* | MA-22-0170 |
| [§31](chapter_31.md) | partial/alias | 19 | 0 | 0 | 301 (tematické aliasy) | MA-31-0020 |
| [§30](chapter_30.md) | partial/alias | 12 | 0 | 0 | 72 (OQ/Q2188 aliasy) | MA-30-0013 |

## Pododdíly pro kontrolu

### §4

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 4.1 Princip | 635–648 | 1/1 | 0 |
| 4.2 Potvrzené typy, vestavěné a lokální balíčky | 649–670 | 5/5 | 0 |
| 4.3 Obsah World Package | 671–685 | 1/1 | 1 |
| 4.4 Official FAX World | 686–700 | 0/0 | 3 |
| 4.6 Category Package | 707–769 | 56/56 | 4 |
| 4.7 Series Package a Calendar Package | 770–788 | 5/5 | 1 |
| 4.8 Měkké závislosti a neúplné skladby | 789–815 | 5/5 | 2 |
| 4.9 Setup Package | 816–833 | 7/7 | 0 |
| 4.10 Vytvoření balíčku z Runu | 834–843 | 14/14 | 0 |
| 4.11 Identity, verze a bezpečné aktualizace Packages | 844–878 | 11/11 | 1 |
| 4.12 ATP Earth a Grand Slamy — rozhodnutí v90 (26. 11. 2026) | 879–888 | 20/20 | 0 |

### §6

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 6.1 Časová identita | 1029–1043 | 3/3 | 0 |
| 6.2 Dokončený týden | 1044–1055 | 1/1 | 0 |
| 6.3 Viewer time machine | 1056–1072 | 4/4 | 0 |
| 6.4 Zobrazení současného časového bodu | 1073–1099 | 7/7 | 1 |
| 6.5 Week Transition | 1100–1131 | 6/6 | 1 |
| 6.6 Globální časová osa a Simulation Slots | 1132–1173 | 7/7 | 2 |
| 6.7 Vnitřní procesní okna weeku | 1174–1187 | 8/8 | 0 |
| 6.8 Season Transition | 1188–1225 | 6/6 | 1 |
| 6.9 Věk, dlouhodobý vývoj a jednotky pravidel — v82 | 1226–1235 | 6/6 | 0 |
| 6.10 Prodloužení Runu, branche a cíle simulace — v82 | 1236–1243 | 7/7 | 0 |
| 6.11 Balíčky a konfliktní kalendáře — v82 | 1244–1249 | 1/0 | 0 |
| 6.12 Kompatibilita starých Runů a implementační hranice — v82 | 1250–1257 | 1/1 | 0 |

### §13

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 13.1 Trvalá identita turnaje | 2198–2239 | 30/25 | 2 |
| 13.2 Přerušení, návrat a zrušení | 2240–2305 | 11/10 | 0 |
| 13.3 Sezonní kalendář | 2306–2370 | 24/17 | 5 |
| 13.3.1 Hromadná práce s Tournament Series | 2371–2384 | 6/6 | 0 |
| 13.4 Délka a fáze turnaje | 2385–2453 | 10/10 | 6 |
| 13.6 Paralelní turnaje | 2458–2471 | 9/6 | 0 |
| 13.8 Lifecycle Tournament Edition | 2488–2517 | 13/13 | 0 |
| 13.9 Veřejná znalost turnaje a announcement | 2518–2552 | 12/9 | 2 |

### §15

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 15.1 Entry systém | 2661–2759 | 28/9 | 3 |
| 15.2 Kapacita pavouku a počet nasazených | 2760–2799 | 0/0 | 4 |
| 15.3 Idealizované sloty a rozmístění hráčů | 2800–2830 | 0/0 | 1 |
| 15.4 BYE | 2831–2854 | 4/4 | 0 |
| 15.5 Q sloty v hlavním pavouku | 2855–2864 | 1/1 | 0 |
| 15.6 Pavoukové kvalifikace | 2865–2890 | 0/0 | 1 |
| 15.8 Lucky loseři | 2911–2936 | 6/6 | 2 |
| 15.9 Odhlášení a náhrady – již rozhodnuté části | 2937–2960 | 4/4 | 1 |
| 15.10 Qualification/Main Draw Freeze a procesní okna | 2961–2995 | 1/1 | 0 |
| 15.11 Ruční úpravy a regenerace losu | 2996–3029 | 16/16 | 1 |
| 15.12 Simulate a Manual | 3030–3037 | 1/1 | 0 |
| 15.13 Konfigurace a označení hráčů | 3038–3063 | 6/6 | 1 |
| 15.14 Obecné skupiny a kombinace skupin s pavoukem | 3064–3124 | 8/7 | 2 |
| 15.15 Rozhodnutá pravidla, férovost a sezonní verze | 3125–3134 | 2/2 | 0 |

### §16

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 16.1 Výchozí formát | 3139–3146 | 1/1 | 0 |
| 16.3 Nenormální výsledky | 3161–3228 | 7/7 | 2 |
| 16.4 Ukládaný detail | 3229–3279 | 3/3 | 0 |

### §17

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 17.1 Rozsahy | 3284–3336 | 13/13 | 4 |
| 17.3 Potvrzení a průběh | 3343–3385 | 5/5 | 1 |
| 17.4 Determinismus | 3386–3397 | 1/1 | 0 |
| 17.5 Task Center a práce na pozadí | 3398–3429 | 7/7 | 1 |
| 17.6 Plánování Candidate Branches | 3430–3444 | 7/7 | 1 |
| 17.6.1 Automatická simulace a režim se zásahy (v71) | 3445–3456 | 5/5 | 0 |
| 17.6.2 Vysvětlení AI, realističnost a historie rozhodnutí (v71) | 3457–3466 | 10/10 | 0 |
| 17.7 Podrobnost a výkon simulace | 3467–3476 | 2/2 | 0 |
| 17.8.1 Granularita a průběh rally | 3485–3527 | 3/3 | 2 |
| 17.8.3 Terminální příčina a oficiální vyřešení | 3534–3579 | 2/2 | 3 |
| 17.9 Match Reconstruction ručně zadaného výsledku | 3584–3631 | 8/8 | 1 |

### §18

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 18.1 MSA Official Ranking | 3636–3679 | 3/3 | 1 |
| 18.2 Platnost a počet výsledků | 3680–3723 | 3/3 | 2 |
| 18.3 Zobrazení hráčů | 3724–3739 | 4/4 | 0 |
| 18.4.1 Nárok a započítávání absence | 3746–3759 | 0/0 | 2 |
| 18.4.4 Použití PR | 3796–3834 | 0/0 | 2 |
| 18.5 Historie rankingu | 3835–3842 | 0/0 | 2 |
| 18.6 Official a Live Ranking | 3849–3863 | 4/4 | 1 |
| 18.7 Další rankingy | 3864–3877 | 2/2 | 0 |

### §14

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 14.1 Kategorie řízené balíčkem | 2557–2594 | 22/22 | 1 |
| 14.2 Současný oficiální testovací katalog tour a kategorií | 2595–2644 | 2/2 | 1 |
| 14.3 Rozsah detailní simulace tour | 2645–2656 | 17/17 | 0 |

### §26

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 26.1 World Tour Finals | 4762–4785 | 5/3 | 0 |
| 26.2 Individual World Championship | 4786–4793 | 2/0 | 0 |
| 26.3 Team World Championship | 4794–4847 | 34/34 | 1 |
| 26.4 Kontinentální mistrovství | 4848–4859 | 3/3 | 0 |
| 26.5 Národní mistrovství | 4860–4867 | 2/2 | 0 |
| 26.6 IFSL a ligový squash | 4868–4873 | 1/1 | 0 |
| 26.7 Olympijské hry | 4874–4881 | 3/3 | 0 |

### §3

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 3.2 Vlastní kalendář a rozsah Runu — rozhodnutí v82 | 431–446 | 6/6 | 0 |
| 3.3 Vytvoření a zahájení Runu | 447–466 | 1/1 | 0 |
| 3.4 Počet Runů a názvy | 467–476 | 2/2 | 0 |
| 3.5 Lokální a vestavěné Runy | 477–504 | 11/11 | 0 |
| 3.6 Kopírování Runu | 505–524 | 24/24 | 0 |
| 3.7 Archivace a odstranění Runu | 525–534 | 4/4 | 0 |
| 3.8 Dokončený Run | 535–552 | 3/3 | 0 |
| 3.9 Výchozí Run a globální přepínání | 553–580 | 15/15 | 0 |
| 3.10 Konfigurace Runu a Official Run defaulty | 581–630 | 59/59 | 0 |

### §7

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 7.1 Branch | 1260–1277 | 10/10 | 0 |
| 7.2 Viewer Branch | 1278–1289 | 3/3 | 0 |
| 7.3 Vytvoření branche | 1290–1309 | 24/24 | 0 |
| 7.4 Změna minulosti | 1310–1344 | 97/97 | 0 |
| 7.5 Archivace branche | 1345–1352 | 7/7 | 0 |
| 7.6 Více alternativních simulací | 1353–1370 | 24/24 | 0 |
| 7.7 Obnovitelné verze po uložení | 1371–1388 | 5/3 | 0 |
| 7.8 Compare States | 1389–1407 | 19/19 | 0 |
| 7.9 Mapa branchí a Historie Runu | 1408–1422 | 25/22 | 0 |
| 7.10 Bez slučování rozdílných simulovaných historií | 1423–1430 | 13/13 | 0 |

### §8

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 8.1 Ruční ukládání | 1433–1458 | 20/19 | 0 |
| 8.2 Varování při odchodu | 1459–1478 | 10/1 | 0 |
| 8.3 Undo potvrzených neuložených změn | 1479–1490 | 9/9 | 0 |

### §24

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 24.1 Úplný export Runu | 4495–4532 | 2/2 | 3 |
| 24.2 Import Runu | 4533–4555 | 1/1 | 1 |
| 24.3 Obecný princip přenositelnosti | 4556–4579 | 2/2 | 1 |

### §25

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 25.1 Audit | 4582–4609 | 2/2 | 1 |
| 25.2 Bezpečné změny | 4610–4628 | 0/0 | 7 |
| 25.3 Úložiště | 4629–4650 | 6/4 | 0 |
| 25.4 Automatická validita Runu | 4651–4670 | 0/0 | 1 |
| 25.5 Osobní Admin poznámky | 4671–4692 | 14/14 | 2 |
| 25.5.1 Hromadné editace, duplikace a šablony (v71) | 4693–4700 | 5/5 | 0 |
| 25.6 World Event Log a Notification Center | 4701–4746 | 6/5 | 7 |
| 25.6.1 Milníky ve sledování hráčů a zemí — rozhodnutí v85 | 4747–4755 | 1/1 | 0 |

### §9

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 9.1 Počáteční hráčský pool | 1495–1512 | 25/25 | 0 |
| 9.2 Pravidelný příchod nových hráčů | 1513–1592 | 70/70 | 0 |
| 9.3 Ruční hráči, lock a regenerace | 1593–1616 | 12/12 | 0 |
| 9.4 Jednotné generování a podmínky — schválený pre-alpha kontrakt v77 | 1617–1636 | 49/48 | 0 |
| 9.5 Budoucí profily — výslovná opt-in vrstva Adminu v77 | 1637–1645 | 23/23 | 0 |
| 9.6 Doplňky jednotného generátoru — rozhodnutí v78 | 1646–1660 | 17/17 | 0 |
| 9.7 Práce s celou dávkou a výběrem — rozhodnutí v79 | 1661–1671 | 23/23 | 0 |
| 9.8 Počáteční svět ze stejných generací jako Run — rozhodnutí v83 | 1672–1689 | 22/22 | 0 |
| 9.9 Přesné kvóty, odchylky a místní regenerace — rozhodnutí v84 | 1690–1703 | 19/19 | 0 |

### §10

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 10.1 Identita | 1708–1741 | 4/4 | 1 |
| 10.2 Základní fyzické údaje | 1742–1771 | 3/3 | 0 |
| 10.3 Původ, Sporting Representation a zařazení do Tour | 1772–1832 | 59/59 | 2 |

### §11

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 11.1 Interní schopnosti a skutečný stav | 1847–1884 | 18/18 | 0 |
| 11.2 Potenciál | 1885–1921 | 8/8 | 2 |
| 11.3 OVR | 1922–1933 | 3/3 | 0 |
| 11.4 Vývoj během kariéry a historický stav | 1934–1976 | 37/37 | 2 |
| 11.5 Forma, Match Sharpness, únava, zdraví a rozhodnutí nastoupit | 1977–2093 | 75/75 | 0 |
| 11.6 Herní styl, gameplan, znalost soupeře a Match Preparation | 2094–2135 | 18/18 | 0 |

### §12

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 12.4 Inactive stav a dobrovolný retirement | 2168–2187 | 6/6 | 0 |
| 12.5 Bez hráčských licencí | 2188–2193 | 1/1 | 0 |

### §5

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 5.1 Populační historie | 893–902 | 2/2 | 0 |
| 5.2 Změny populačních dat | 903–910 | 1/1 | 0 |
| 5.3 Country Model V1: sampling a conversion | 911–947 | 4/4 | 1 |
| 5.4 CSV/XLSX import zemí a populace | 948–982 | 8/8 | 1 |
| 5.5 Zjednodušená geografie, cestování a časová pásma | 983–1024 | 4/4 | 1 |

### §21

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 21.2.1 Rivality | 4005–4022 | 8/8 | 0 |
| 21.3 Rekordy | 4023–4041 | 4/4 | 4 |
| 21.3.1 Výchozí rekordy a jejich pořadí — rozhodnutí v84 | 4042–4053 | 6/6 | 0 |
| 21.4 Awards | 4054–4063 | 2/2 | 0 |
| 21.5 Osobní milníky a kariérní historie — rozhodnutí v85 | 4064–4073 | 1/1 | 0 |

### §19

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 19.1 Prize money | 3882–3919 | 1/1 | 2 |

### §20

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 20.1 Disciplinární případy | 3957–3974 | 1/1 | 2 |
| 20.2 Doping | 3975–3982 | 1/1 | 0 |

### §27

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 27.6 Globální horní lišta | 4937–4952 | 0/0 | 5 |
| 27.8 Úplné přehledy Runů a branchí | 4959–4968 | 0/0 | 2 |
| 27.10 Viewer navbar a veřejné weby | 4997–5004 | 0/0 | 2 |
| 27.11 Kontextové přepínání Viewer/Admin | 5005–5010 | 0/0 | 2 |
| 27.12 Globální kořen a hierarchie log | 5011–5029 | 0/0 | 6 |
| 27.13 Globální a Runový Admin scope | 5030–5038 | 0/0 | 3 |
| 27.14 Run Home | 5039–5048 | 0/0 | 4 |
| 27.15 Přehledové stránky kategorií a World | 5049–5065 | 0/0 | 1 |
| 27.16 Rankings & Analytics jako pracovní kategorie | 5066–5078 | 2/2 | 1 |
| 27.17 Schválený frontendový základ první pre-alpha (10. 10. 2026, v75) | 5079–5105 | 1/1 | 3 |
| 27.18 Runs a Packages — schválený frontendový tok (11. 10. 2026, v76) | 5106–5123 | 1/1 | 0 |
| 27.19 Players, generátor a World — schválený frontendový kontrakt v77 | 5124–5142 | 10/10 | 2 |
| 27.21 Navazující Admin stránky — schválený frontendový kontrakt v79 | 5148–5176 | 0/0 | 2 |
| 27.22 Rekordy zemí, historie branchí a rozhodovací pauzy — schválený kontrakt v80 (12. 10. 2026) | 5177–5203 | 16/16 | 0 |
| 27.23 Ovládání simulace, sledování a diagnostické podklady — schválený kontrakt v81 (14. 10. 2026) | 5204–5231 | 7/7 | 0 |
| 27.24 Rekordy, kombinovatelné filtry a Saved Views — rozhodnutí v84 | 5232–5240 | 1/1 | 0 |

### §1

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 1.1 Co má Squash Engine být | 263–277 | 25/15 | 0 |
| 1.2 Současný sportovní rozsah | 278–295 | 16/16 | 0 |
| 1.3 Produkt pro jednoho uživatele | 296–301 | 2/2 | 0 |
| 1.4 Co nyní není součástí enginu | 302–325 | 35/35 | 1 |

### §2

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 2.1 Dvě části jednoho produktu | 328–338 | 8/8 | 0 |
| 2.3 Admin mód | 353–377 | 48/44 | 0 |
| 2.4 Kontextové přepínání Viewer ↔ Admin | 378–393 | 13/13 | 0 |
| 2.5 Zobrazování skrytých informací | 394–411 | 4/4 | 0 |

### §23

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 23.1 Globální vyhledávání | 4330–4350 | 3/3 | 1 |
| 23.2 Profily hráčů | 4351–4360 | 2/2 | 0 |
| 23.3 Juniorský / prospect profil | 4361–4405 | 21/19 | 3 |
| 23.5 Viewer jako prostředí více veřejných webů | 4429–4438 | 1/1 | 0 |
| 23.6 Historická MSA homepage | 4439–4452 | 3/3 | 0 |
| 23.7 Run switcher a výchozí kontext | 4453–4462 | 0/0 | 4 |
| 23.8 Osobní navigace | 4463–4480 | 8/8 | 0 |
| 23.9 Scores a Match Replay | 4481–4492 | 1/1 | 0 |

### §22

| Pododdíl | M | U B/C (první vlastní lokátor) | Neadresované neprázdné řádky |
|---|---|---:|---:|
| 22.1 Absolute a Viewer perspektiva | 4078–4088 | 3/3 | 1 |
| 22.2 Univerzální index odchylky a překvapivosti | 4089–4106 | 4/4 | 1 |
| 22.3 Nezávazný Forecast Engine | 4107–4122 | 4/4 | 1 |
| 22.4 Počet pokusů, přesnost, výkon a report | 4123–4146 | 18/18 | 0 |
| 22.6 Forecast Markets, kurzy a historie pravděpodobností | 4153–4179 | 11/11 | 4 |
| 22.7 Future Locks a jejich použití | 4180–4194 | 8/8 | 1 |
| 22.8 Granularita a typy podmínek | 4195–4200 | 2/2 | 0 |
| 22.9 Proveditelnost, absolutní pravděpodobnost a síla vynucení | 4201–4216 | 6/6 | 1 |
| 22.10 Více locků, varování a konflikty | 4217–4231 | 8/8 | 0 |
| 22.11 Scenario Direction jako odlišný běžný směr | 4232–4241 | 3/3 | 0 |
| 22.12 Forecast seed, identita vzorku a přesné opakování | 4242–4256 | 4/4 | 1 |
| 22.13 Adaptivní Forecast Visualizer | 4257–4273 | 8/8 | 1 |
| 22.14 Filtry, podmíněné pohledy a Rare Event Accelerator | 4274–4293 | 10/10 | 1 |
| 22.15 Scenario Inspector, připnuté scénáře a převod na branch | 4294–4310 | 11/11 | 1 |
| 22.16 Vysvětlení scénáře a counterfactual analýza | 4311–4327 | 3/3 | 1 |

**§4 first residual pass:** 13 gaps mapped, 24 U each assessed, 104 U each remain; prioritize Category hierarchy + package version/restore/export next, original MA IDs unchanged.

**§4 second residual:** R4H/X/V 81 U each assessed, 23 remain. §14 shared R4H 18 assessed; chapter subsection snapshots above not new counts. Next §4 remaining evidence on operation scope, mapping/partial conflict, attention & actual authority.

**§4 residual 3:** 343/344 assessed each, D03 only unresolved compliance evidence. No new IDs; §13 virtual plan reuse +5 P both. Move to §6 remaining 57/56 U and six unaddressed lines, then §13.

**§6 residual R6A–E:** 239/239 assessed, U 18/18; 6 M rows crosslinked as aliases (0* means no mechanically unaddressed line after alias mapping). No new IDs, no new tests. Remaining §6 U in exact table, then §13.

**§6 R6F–H:** 257/257 E posouzených B/C, U0/0, V21/21; priorita nyní §13 U110/91. Neuzavřený sémantický denominator nad rámec recorded MA a cross-chapter aliases.

**§13 R13I/L:** 169/182 assessed, U 71/58; §13.1 2 unaddressed M lines reconciled as aliases, scope M2196. T13-3 focus generic same-Series overlap and duplicate plan, no new IDs. Next §13.3.

**§13 R13P/B:** 196/202 assessed, U 44/38; §13.3/3.1 recorded U now resolved; 5 locators aliases. T13-4 downstream actual create-only date/points mismatch, no new MA. Next §13.4.

**§13 R13SC/AV:** 215/218 assessed, U 25/22; §13.4/6 recorded U resolved, 6 locators aliasy, remaining §13.8/9. No new tests or MA.

**§13 R13LC/PUB:** 240/240 E assessed B/C, U0/0; aliased remaining 3 M rows (incl chapter scope). T13-5 scoped generic Entry guard; no new MA. Next §15.

**§15 R15A:** 269/270 assessed, U 49/48; §15.1 recorded U resolved, 3 locators aliasy. No new tests or MA. Next BYE/Q/LL/draw.

**§15 R15BY/LL/WD:** 285/286 assessed, U 33/32; §15.2–10 recorded U resolved, 9 M locators aliases. Next §15.11–15. No new tests or MA.

**§15 R15EDIT/MODE/BADGE/GROUP/POL:** 318/318 E assessed B/C, U0/0; 5 remaining physical M locators aliases. No new MA/tests. MA6143 / E5593 / assessed B4124 C4166 / verified B306 C264 / U1469/1427. Not full spec denominator. Next §16 residual 11/11.

**§16 R16FMT/DQ/NC/REASON/TIME/TEAM/HEALTH:** 126/126 E assessed B/C, U0/0; 2 physical M locators already aliases. MA6143 / E5593 / assessed B4135 C4177 / verified B306 C264 / U1458/1416. No new tests or MA. Next §17.

**§17 R17SCOPE/STEP/EFFORT/TASK/DESKTOP/CB/IV/AI:** 267/282 E assessed B/C, U15/15; 7 physical M locators aliases. MA6143 / E5593 / assessed B4183 C4225 / verified B306 C264 / U1410/1368. Next §17.7–9. No new tests or MA.

**§17 R17PROFILE/CAUSE/RULES/RCN/PROB:** 282/282 E assessed B/C, U0/0; 6 remaining physical M aliases. MA6143 / E5593 / assessed B4198 C4240 / verified B306 C264 / U1395/1353. No new MA/tests. Next §18.

**§18 residual:** 134/134 E assessed B/C, U0/0; 11 physical M aliases. MA6143 / E5593 / assessed B4214 C4256 / verified B306 C264 / U1379/1337. No new tests or MA. Next §14.

**§14 residual:** 70/70 E assessed B/C, U0/0; 3 physical M aliases. MA6143 / E5593 / assessed B4237 C4279 / verified B306 C264 / U1356/1314. No new tests or MA. Next §26.

**§26 residual:** 118/118 E assessed B/C, U0/0; 2 M aliases. MA6143 / E5593 / assessed B4287 C4325 / verified B306 C264 / U1306/1268. No new tests or MA. Next §3/7/8 and §24/25.

**§3 R03CAL/SCOPE/L/BUILT/LAB/COPY/ARCH/DONE:** 390/464 E assessed B/C, U74/74. MA6143 / E5593 / assessed B4338 C4376 / verified B306 C264 / U1255/1217. Reuse earlier V tests only as limited evidence, no new V/MA/tests. Next §3/0351 onward.

**§3 R03NAV/POL/ISO/INH/HIER/FIELD:** 464/464 E assessed B/C, U0/0. MA6143 / E5593 / assessed B4412 C4450 / verified B306 C264 / U1181/1143. Eight atomized chapters B1741/C1771 assessed of2645, V unchanged. No new MA/tests. Next §7.

**§7 R07ISO/VIEW/BOUND/CHECK/RISK/DRFT:** B127 C132 of317 E assessed, U190/185; 37B/37C newly assessed. MA6143 / E5593 / assessed B4449 C4487 / verified B306 C264 / U1144/1106. Eight atomized chapters B1778/C1808 assessed E2645, V unchanged. Next §7.4. No new tests or MA.

**§7.4 R07PAST/HARD/ATTR:** 80B/80C U assessed, now B207/C212 of317 E, U110/105. MA6143 E5593 assessed B4529 C4567 V306/264 U1064/1026, eight atomized chapters B1858/C1888 of2645, V unchanged. Restore/Fork separate, no generic hard override or 3 historical attribute modes. Next MA-07-0181–0198, §7.5–10.

**§7.4–8 R07DEV/ARCH/CAND/VERS/CMP:** 72B/70C U assessed, now B279/C282 of317 E, U38/35. MA6143 E5593 assessed B4601 C4637 V306/264 U992/956; eight atomized chapters B1930/C1958 of2645, V unchanged. Next §7.9–10.

**§7 R07MAP/HIST/SEP:** 38 B/35 C U assessed, now B/C317/317 E, U0/0. MA6143 E5593 assessed B4639 C4672 V306/264 U954/921; eight atomized chapters B1968/C1993 of2645, V unchanged. Viewer badge ignored in map props, no full time-axis or compatible change transfer. Next §8.

**§8 R08SAVE/SEL/NAV/REC/UNDO:** 39 B/29 C U assessed, now B/C73/73 E, U0/0. MA6143 E5593 assessed B4678 C4701 V306/264 U915/892; eight atomized chapters B2007/C2022 of2645, V unchanged. General draft discard, global Save, direct save-and-leave, shared Undo/Redo absent. Next §24/25.

**§24/25 R24SET/PORT and R25DRAW/SIZE/NOTE/BULK/NEWS:** 39 B/36 C U assessed, now §24 64/64 both, §25 139/139 both. 5+18 physical source locators reconciled without new IDs. MA6143 E5593 assessed B4717 C4737 V306/264 U876/856; eight atomized aggregate B2007/C2022 of2645 unchanged. Next §9.

**§9.1–2 R09OPEN/HEALTH/MEM/PRO/RANK/EXC:** 74 B/C U assessed, now B298/C299 of484 E U186/185, V1/1. MA6143 E5593 assessed B4791 C4811 V306/264 U802/782; eight atomized aggregate B2081/C2096 of2645. Next MA-09-0163 onward.

**§9.2–4 R09VIS/IMPORT/Q/UI/PREH:** 68B/67C U assessed, now B/C366 of484 E U118/118, V1/1. MA6143 E5593 assessed B4859 C4878 V306/264 U734/715; eight atomized aggregate B2149/C2163 of2645. Next MA-09-0303 onward.

**§9.5–7 R09FUT/NAM/DRAFT/TABLE/BULK/ADD:** 74 B/C U assessed, now B/C440 of484 E U44/44, V1/1. MA6143 E5593 assessed B4933 C4952 V306/264 U660/641; eight atomized aggregate B2223/C2237 of2645. Next MA-09-0443 onward. FIND-09-009 selected append clears remainder; V privacy test stopped before assertions (correct prior wording).

**§9.8–9.9 R09HIST/REGEN/NAT/STOP/TAIL:** 44B/C U assessed, now B/C484/484 E U0/0, V1/1. MA6143 E5593 assessed B4977 C4996 V306/264 U616/597; eight atomized aggregate B2267/C2281 of2645. Next §10.

**§10 R10CORE/REP/GUARD/TOUR:** final 66B/C U assessed, now E240/240 both, U0/0, V6/6. MA6143 E5593 B5043/C5062 V306/264 U550/531; eight atomized aggregate B2333/C2347 of2645. Next §11.

**§11 R11CAT/BR/AI/POT/EXP:** 64B/C U assessed, now E687/784 both, U97/97, V64/64. MA6143 E5593 B5107/C5126 V306/264 U486/467; eight atomized aggregate B2397/C2411 of2645. Next §11 Form, physical/mental state, Health and AI.

**§11 R11FORM/MENT/RES/H/EFF/PREP:** final 97B/C U assessed, now E784/784 both, U0/0, V64/64. Correction MA-11-0409 I→INC (separate +0.035 set-winner momentum bonus). MA6143 E5593 B5204/C5223 V306/264 U389/370; eight atomized aggregate B2494/C2508 of2645. Next §12 and §5.

**§5 R05DATA/CSV/TRAVEL a §12 R12L:** final 19+7 B/C U assessed, now E135/135 a E41/41 both, U0/0. Three physical locators §5 aliases reconciled, §12 zero. MA6143 E5593 B5230/C5249 V306/264 U363/344; eight atomized aggregate B2494/C2508 of2645 unchanged. Next §21, §19/20.

**§19/20/21 R19AI/PA R20POL R21RV/REC/AW:** final 1+2+21 B/C U assessed, four new independent payout stage IDs MA-19-0062–65, physical locators reconciled. E59/15/65 all assessed. MA6147 E5597 B5258/C5277 V306/264 U339/320; eight atomized aggregate B2494/C2508 of2645 unchanged. Next §27, then §1/2.

**§27 R27UX/WORLD/STOP/MATCH/FUT:** final 39B/C U assessed, now E272/272 B/C, no new V. 34 physical locators aliases reconciled. MA6147 E5597 B5297/C5316 V306/264 U300/281; eight atomized aggregate B2494/C2508 of2645 unchanged. Next §1/2.

**§1 R01CORE/SPORT/SCOPE:** final B78/C68 U assessed, now E88/88 both, V1/1 unchanged. MA6147 E5597 B5375/C5384 V306/264 U222/213; eight atomized aggregate B2572/C2576 of2645. Next §2, then §23/22.

**§2 R02PA/OVR/CAND/HIST/MODE/PUB:** final B73/C69 U assessed, now E195/195 both, V10/9 unchanged. MA6147 E5597 B5448/C5453 V306/264 U149/144; original eight atomized aggregate both 2645/2645, V267/225. Next §23/22, §31/30 and genuine D03 compliance remaining.

**§23 R23SEARCH/YOUTH/NEWS/PREF:** final B39/C37 U assessed, now E99/99 both, physical locators aliases. MA6147 E5597 B5487/C5490 V306/264 U110/107; eight atomized aggregate both2645/2645 unchanged. Next §22.

**§22 R22PUB/MET/FORE/LOCK/SEED/VIS/RARE/SC:** final 103B/C U assessed, now E147/147 both, physical locators aliases, no new V. MA6147 E5597 B5590/C5593 V306/264 U7/4; eight atomized aggregate both2645/2645 unchanged. Next §30 (1/1), §31 (5/2), §4 D03 (1/1), then full semantic reconciliation and action priority plan.

## Závěrečný mechanický odečet

Deterministicky projity skutečné řádky začínající MA-CC-NNNN v chapter_*.md: 6 147/6 147 unikátních, přesně 7 buněk v každém řádku, shodná sada 550 neúčinných (541 UNDECIDED, 9 SUPERSEDED), 5 597 E. Nezapočten PR sloupec, ostatní tabulky/aliasy ani historické statusy.

| Stav | B | C |
|---|---:|---:|
| IMPLEMENTED & VERIFIED | 306 | 264 |
| IMPLEMENTED | 765 | 724 |
| PARTIAL | 2957 | 3083 |
| INCORRECT | 157 | 144 |
| NOT IMPLEMENTED | 1411 | 1381 |
| NOT YET AUDITED | 1 | 1 |
| UNDECIDED | 541 | 541 |
| SUPERSEDED | 9 | 9 |

**Jedna zbývající neprověřená zapsaná položka**: MA-04-0368 D03, stejná na obou pinech, chybí nový finální distribuční artefakt/rights clearance; viz §4 R4RIGHTS. Nejde o chybu sportu ani důvod opakovaně kontrolovat nezměněný source. §30 R30CAL a §31 R31ATP/R31FAX/R31HW/R31STOP došetřily dalších 6 B/3 C U. V unchanged, žádný nový runtime test. Osmi atomizovanými kapitolami 2645/2645 E B/C (V267/225).

**Co není uzavřeno:** nezávislá atomizace všech větných a cross-chapter detailů ve zbylých kapitolách není certifikována. Fyzické lokátory v tematických kapitolách byly reconciled, §28–36 z velké části alias/provenance; staré mechanické počty §30/31 neznamenají 373 nezávislých neprověřených požadavků. Není dovoleno odvozovat úplný produktový denominator nebo procento připravenosti. Za implementace doplňovat skutečně nezávislé nalezené detaily a zachovat ID; praktické pořadí práce v [plánu](prealpha_execution_plan.md). Tento pracovní audit je předán, nejde o release clearance.
