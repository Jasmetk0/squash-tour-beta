# Vývoj výkonu enginu, listopad až prosinec 2026

Metodika je v [PAIRED_ENGINE_BENCHMARK.md](PAIRED_ENGINE_BENCHMARK.md). Úplné
reporty a data jsou ve složce
[diagnostics/paired_engine_bench](diagnostics/paired_engine_bench).

## Hlavní závěry

1. **Gen II je na stejné sportovní zátěži přibližně 28× až 34× rychlejší než
   Gen I.** Platí pro 32 a 72 hráčů, týdny 3 a 4 první sezony a jeden počítač.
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

Notebook s i7-9750H, 16 GB RAM, Windows 10, Python 3.12.10. Každá verze
nejméně dvakrát, v samostatných procesech a v symetrickém pořadí. Hlavní údaj
je součet Preview, Execute a Save bez HTTP. V závorce je nejhorší a nejlepší
dvojice průchodů.

| Srovnání | Hráči, týdny | Hlavní údaj | Save | Paměť |
|---|---|---:|---:|---:|
| Gen I 20. 11. → Gen I 30. 11. | 32, W3–W4 | 1,48× (1,46–1,49) | 1,63× | o 16 % méně |
| Gen I 20. 11. → Gen I v `buuk` | 32, W3–W4 | 1,50× (1,48–1,53) | 1,71× | o 20 % méně |
| Gen I 30. 11. → Gen II v `buuk` | 32, W3–W4 | 34,5× (32,3–36,8) | 110× | o 50 % méně |
| Gen I 30. 11. → Gen II v `buuk` | 72, W3–W4 | 28,4× (24,8–32,4) | 106× | o 54 % méně |

Verze: Gen I 20. 11. je `a318992e`, Gen I 30. 11. je `c1d3b896`, `buuk` je
`fa4cd02d` z 15. prosince.

Databáze ve 32hráčovém měření narostla u Gen I o 7,5 MiB a u Gen II o 0,4 MiB.
Gen I přitom zapsala na disk 23 MiB, Gen II necelý 1 MiB.

Reporty: [gen1-month-32](diagnostics/paired_engine_bench/gen1-month-32.md),
[transport-32](diagnostics/paired_engine_bench/transport-32.md),
[generations-72](diagnostics/paired_engine_bench/generations-72.md).

Během měření se 72 hráči a v závěru měření HTTP na počítači běžela hra a rychlost
procesoru kolísala. Rozdíl mezi generacemi je mnohem větší než toto kolísání.
Poslední průchod se 72 hráči nástroj zastavil kvůli nedostatku paměti, proto se
porovnávají jen týdny 3 a 4.

## Orientační zjištění

- **Cena HTTP.** U Gen I se ztrácí v šumu, medián je vyšší asi o 5 %. U Gen II
  přidalo HTTP k deseti příkazům a osmi Save přibližně půl sekundy, z 0,89 s na
  1,38 s. Krátké operace Gen II tak HTTP zdržuje znatelně.
- **Listopadové optimalizace na ARM.** V noci na 29., 30. listopadu a 1. a 2.
  prosince doběhl týden 15 za 14 015 s u kontrolního enginu, za 11 572 s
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
| Gen I giant, `c1d3b896`, 3 stroje | týden 8 až 10 první sezony | 26–32 | 3,7–4,9 GiB |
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
asi 1,5× se mezi samostatně přidělenými stroji nedá poznat vůbec.

## Paměť

- Gen I v týdnu 9 s 1 000 hráči: 7,1 GiB 20. listopadu, 4,2 GiB na konci
  listopadu na stejném typu systému. Každá z verzí má jeden běh, paměť ale mezi
  stroji kolísá jen o jednotky procent.
- Další listopadové a prosincové optimalizace už paměť Gen I téměř nezměnily.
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
- **Rozsah důkazu.** Párová měření pokrývají krátký úsek první sezony. Poměr
  Gen I a Gen II se s délkou historie může změnit.
- **C++ zapisovač.** Na tomto počítači chybí překladač, měří se zapisovač
  v Pythonu.

## Doporučení pro další experimenty

1. **Každé tvrzení o zrychlení doložit párem na jednom stroji.** V GitHub Actions
   má referenční i nová verze běžet ve stejné úloze, ne ve dvou.
2. **Optimalizace Gen II měřit na delším úseku.** Gen II odehraje se 72 hráči
   desítky týdnů za minutu, takže je dostupná i celá sezona.
3. **Přednostně řešit paměť a studené otevření Gen II.** Po dvou FAX sezonách
   jsou to větší překážky než rychlost zápasů.
4. **C++ zapisovač změřit na Linuxu** přes `--setting B:SQUASH_GEN2_CPP_CANONICAL=on`.
5. **Přidat druhou zátěž jen pro Gen II** s kvalifikací, Finals a přechodem
   sezony. Gen I ji neumí, mezi generacemi se tedy porovnávat nebude.
6. **Dlouhé běhy Gen I už neopakovat.** Zpomalování s historií je doložené.

### Otázka pro rozhodnutí o determinismu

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
