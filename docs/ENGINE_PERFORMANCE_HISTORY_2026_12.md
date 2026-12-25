# Vývoj výkonu enginu, listopad až prosinec 2026

Metodika je v [PAIRED_ENGINE_BENCHMARK.md](PAIRED_ENGINE_BENCHMARK.md). Úplné
reporty a data jsou ve složce
[diagnostics/paired_engine_bench](diagnostics/paired_engine_bench).

## Hlavní závěry

1. **Gen II je na stejné sportovní zátěži s 1 000 hráči 35× rychlejší než Gen I**
   a potřebuje 5,7× méně paměti. Platí pro týdny 3 až 5 první sezony na jednom
   počítači.
2. **Gen I se od 20. do 30. listopadu zrychlila 1,48×.** Mezi 30. listopadem
   a dnešním `buuk` už další zrychlení na této zátěži není prokazatelné.
3. **Sportovní výsledky se přitom nezměnily.** V párových měřeních se shodly
   všechny otisky sportovního stavu po každém Save. Ve 34 historických bězích
   se neliší výsledek žádného společného turnaje.
4. **Historické hodinové běhy se nedají porovnávat mezi sebou.** Stejný engine
   běžel na různých runnerech až 1,5× odlišně rychle.
5. **Gen I zpomaluje s délkou historie.** Týden 15 trval přibližně 8× déle než
   týden 5, přestože oba obsahují jediný turnaj pro čtyři hráče.

## Prokazatelná zrychlení

Notebook s i7-9750H, 16 GB RAM, Windows 10, Python 3.12.10. Každá verze běžela
dvakrát, v samostatných procesech a v symetrickém pořadí. Hlavní údaj je součet
Preview, Execute a Save bez HTTP. V závorce je nejhorší a nejlepší dvojice
průchodů.

| Srovnání | Hráči, týdny | Hlavní údaj | Save | Paměť |
|---|---|---:|---:|---:|
| Gen I 20. 11. → Gen I 30. 11. | 32, W3–W4 | 1,48× (1,46–1,49) | 1,63× | o 16 % méně |
| Gen I 20. 11. → Gen I v `buuk` | 32, W3–W4 | 1,50× (1,48–1,53) | 1,71× | o 20 % méně |
| Gen I 30. 11. → Gen II v `buuk` | 32, W3–W4 | 34,5× (32,3–36,8) | 110× | o 50 % méně |
| Gen I 30. 11. → Gen II v `buuk` | 72, W3–W5 | 38,6× (38,5–38,8) | 131× | o 64 % méně |
| **Gen I 30. 11. → Gen II v `buuk`** | **1 000, W3–W5** | **35,0× (34,4–35,6)** | **114×** | **o 82 % méně** |

Verze: Gen I 20. 11. je `a318992e`, Gen I 30. 11. je `c1d3b896`, `buuk` je
`fa4cd02d` z 15. prosince.

### Podrobně: 1 000 hráčů

Tři týdny, 6 zápasů, 358 výměn, 18 příkazů a 14 Save v každém průchodu.

| | Gen I | Gen II |
|---|---:|---:|
| Preview + Execute + Save | 311,3 s | 8,9 s |
| Inspect | 98,0 s | 2,7 s |
| Týdnů za minutu | 0,44 | 15,5 |
| Save za minutu | 2,1 | 72 |
| Zápasů za minutu | 0,9 | 31 |
| Vrchol paměti | 1 987 MiB | 350 MiB |
| Růst databáze | 84,6 MiB | 5,6 MiB |
| Zapsáno na disk | 520 MiB | 10 MiB |
| Studené otevření | 39,4 s | 6,5 s |

Náskok Gen II během měřených týdnů rostl: 14× v týdnu 3, 32× v týdnu 4 a 51×
v týdnu 5. Týdny 4 a 5 mají stejnou zátěž, přesto Gen I v týdnu 5 potřebovala
o 40 % více času. Gen II nezpomalila.

Reporty: [giant-1000](diagnostics/paired_engine_bench/giant-1000.md),
[generations-72](diagnostics/paired_engine_bench/generations-72.md),
[transport-32](diagnostics/paired_engine_bench/transport-32.md),
[gen1-month-32](diagnostics/paired_engine_bench/gen1-month-32.md),
[gen2-progress-72](diagnostics/paired_engine_bench/gen2-progress-72.md).

### Nezačleněná Gen II proti `buuk`

Porovnává se `fa4cd02d` s dnešní integrační větví `baa65ef2`, 72 hráčů, týdny
3 až 12, 49 zápasů.

- Execute je prokazatelně 1,27× rychlejší.
- Celek Preview, Execute a Save je rychlejší 1,23×. Opakování se liší o méně než
  1 %, nástroj ale výsledek označil za orientační, protože sonda procesoru
  kolísala o 13 %. Pravidlo jsem kvůli lepšímu výsledku neměnil.
- Save, paměť ani velikost databáze se na této zátěži nezměnily.
- Obě verze odehrály stejnou sezonu, včetně vývoje hráčů.

### Cena HTTP u Gen II

HTTP prodloužilo stejné operace z 20,1 s na 29,5 s, tedy o 47 %. Nejvíc přidává
Inspect, protože se přenáší celý stav. U Gen I se cena HTTP ztrácí v šumu.

## Orientační zjištění

- **Listopadové optimalizace na ARM.** Během čtyř nocí od 28. listopadu do
  1. prosince doběhl týden 15 za 14 015 s u kontrolního enginu, za 11 572 s
  u `c1d3b896` a za 10 388 s u verze z #1970. Stejný kontrolní engine se tehdy
  mezi nocemi lišil jen o 3 %. Jde však o jiné stroje a po jednom běhu.
- **Změna od 20. listopadu na linuxu x64.** Týden 9 trval 7 047 s, na konci
  listopadu 2 536 s. Část rozdílu může způsobit jiný stroj.

## Změna samotné zátěže

Dnešní hodinový test Gen II je jiná úloha než historický giant. Má 5 258 zápasů
za sezonu místo 272, delší sezonu, kvalifikace, Finals a vlastní přihlašování
hráčů. Úplné srovnání je v
[metodice](PAIRED_ENGINE_BENCHMARK.md#rozdíl-mezi-historickým-a-dnešním-hodinovým-testem).

| Dnešní hodinové běhy | Uloženo | Zápasy | Vrchol paměti |
|---|---|---:|---:|
| Gen I giant, `c1d3b896`, 3 stroje | týden 8 až 10 první sezony | 26–32 | 3,6–4,8 GiB |
| Gen II FAX, `baa65ef2`, 4 stroje | 129 až 156 týdnů | 5 843–8 557 | 7,9 GiB |

Z těchto dvou řádků nelze spočítat zrychlení. Ukazují jen, že Gen II dnes zvládne
za hodinu sezony, ke kterým se Gen I nedostala.

## Vliv hardwaru

| Stejný engine a stejná zátěž | Rozdíl mezi nejrychlejším a nejpomalejším strojem |
|---|---:|
| Gen I kontrolní, linux x64, tři noci v listopadu | 1,48× |
| Gen I kontrolní, Windows, tři noci v listopadu | 1,46× |
| Gen I kontrolní, linux ARM, tři noci v listopadu | 1,03× |
| Gen I `c1d3b896`, linux ARM, 30. listopadu a dnes | 1,43× |
| Gen II `baa65ef2`, čtyři linuxové runnery dnes | 1,50× |

ARM runner tedy vypadal stabilně jen během těch tří nocí. Zrychlení menší než
asi 1,5× se mezi samostatně přidělenými stroji nedá spolehlivě poznat.

## Paměť

- Gen I v týdnu 9 s 1 000 hráči: 7,1 GiB 20. listopadu, 4,2 GiB na konci
  listopadu na stejném typu systému. První údaj je z jediného běhu, paměť ale
  mezi stroji kolísá jen o jednotky procent.
- Pozdější listopadové a prosincové verze už paměť Gen I téměř nezměnily.
  V týdnu 15 zůstává kolem 7,8 GiB.
- Gen II v hodinovém FAX běhu dosáhla na všech čtyřech strojích téměř stejného
  vrcholu 7,9 GiB. Příčinu jsem nezkoumal.

## Regrese a omezení

- **Otevření databáze v Gen I.** Studené otevření se od 20. do 30. listopadu
  prodloužilo z 9,3 s na 10,4 s. Průchody se nepřekrývají, rozdíl je ale menší
  než povolené kolísání počítače, proto zůstává jen orientační.
- **Studené otevření Gen II.** Po 129 až 156 týdnech FAX trvalo 115 až 137 s.
- **Žádný historický giant nedohrál sezonu.** Nejdál došel běh, který uložil
  týden 20 první sezony po 16 622 s.
- **Rozsah důkazu.** Srovnání generací pokrývá dva až tři týdny první sezony
  a jen 3 až 6 zápasů. Nejde o předpověď pro celou kariéru.
- **C++ zapisovač.** Na tomto počítači chybí překladač, měří se zapisovač
  v Pythonu.
- **Rušení.** Konec měření `transport-32` rušila spuštěná hra. Stejně rušené
  první měření se 72 hráči nahradilo opakování v klidu.
- **Přepočet.** U `gen1-month-32` a `transport-32` jsem po měření opravil pravidlo
  pro sílu důkazu u paměti a disku a reporty znovu sestavil z uložených průchodů.
  Naměřené hodnoty se nezměnily.

## Doporučení pro další experimenty

1. **Každé tvrzení o zrychlení doložit párem na jednom stroji.** V GitHub Actions
   má referenční i nová verze běžet ve stejné úloze, ne ve dvou.
2. **Přednostně řešit paměť a studené otevření Gen II.** Po dvou FAX sezonách
   jsou to větší překážky než rychlost zápasů.
3. **Optimalizace Gen II měřit na delším úseku.** Deset týdnů se 72 hráči trvá
   asi 20 s, takže je dostupná i celá sezona.
4. **C++ zapisovač změřit na Linuxu** přes `--setting B:SQUASH_GEN2_CPP_CANONICAL=on`.
5. **Přidat druhou zátěž jen pro Gen II** s kvalifikací, Finals a přechodem
   sezony. Gen I ji neumí, mezi generacemi se tedy porovnávat nebude.
6. **Dlouhé běhy Gen I už neopakovat.** Zpomalování s historií je doložené.

## Otázka pro Radima: determinismus vývoje hráčů

Týdenní vývoj hráčů závisí na ID uložené revize a to produkční engine losuje.
Dvě kariéry se stejným seedem a stejnými příkazy proto mají odlišný vývoj hráčů.

Ověřeno na Gen II z `buuk`, 32 hráčů, týdny 3 až 6. Se stejnými ID revizí se
neliší žádný hráč. S jinými ID má na konci jiné atributy 13 z 36 hráčů. U Gen I
se vývoj při náhodných ID lišil také. Zdrojem je `checkpoint.fingerprint` ve
funkci `develop_and_recover` v
`src/beta_engine/domain/players/calendar_sporting_week.py`.

Benchmark to obchází pevnou řadou ID a produkční kód nemění. Jestli je takové
chování žádoucí, musí rozhodnout Radim. Případná změna by ovlivnila nové
i rozehrané kariéry.

## Poznámky autora měření

Toto jsou názory a odhady, ne naměřená fakta.

- **Přechod na Gen II byl podle mě správné rozhodnutí.** Gen I po každém kroku
  znovu zpracovává celý rostoucí stav. To další drobné optimalizace neodstraní,
  a listopadové výsledky to potvrzují: po 30. listopadu se zrychlování zastavilo.
- **Gen I bych nechal jen jako kontrolu správnosti.** Shoda otisků mezi
  generacemi je cennější než její rychlost. Dokud běží, dá se s ní ověřovat
  každá změna sportovní logiky.
- **Násobku 35× bych nepřikládal přehnaný význam.** Je to poctivé číslo pro krátký
  a řídký úsek. V nabitém FAX kalendáři bude o rychlosti rozhodovat samotná
  simulace zápasů, kterou obě generace počítají podobně.
- **U velkých světů bych se zaměřil na přechod týdne.** S 1 000 hráči zabral 63 %
  času Gen II. Se 72 hráči a více zápasy naopak 80 % zabraly sloty se zápasy.
  Optimalizace je proto potřeba zkoušet na obou velikostech.
- **Největší riziko pro dlouhé kariéry vidím v růstu dat.** Hodinový FAX běh měl
  po 156 týdnech databázi 1,4 GiB. Při stejném tempu by deset sezon znamenalo
  kolem 5 až 6 GiB, spíš víc, protože první sezona byla bez zápasů.
- **Admin může být znatelně svižnější bez zásahu do enginu.** Skoro třetinu času
  přes HTTP tvoří převod a přenos dat. Pomohl by menší Inspect nebo posílání změn.
- **Integrační větev `baa65ef2` bych začleňoval po menších částech.** Od `buuk` ji
  dělí 385 commitů. Na této zátěži přináší 1,2× až 1,3×, její hlavní hodnota je
  tedy ve funkcích, ne v rychlosti.
- **Hodinové běhy v Actions mají smysl jako zkouška výdrže.** Jako měření
  rychlosti jsou slabší než desetiminutový pár na jednom počítači.
