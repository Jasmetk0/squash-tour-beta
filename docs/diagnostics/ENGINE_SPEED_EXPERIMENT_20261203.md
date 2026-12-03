# Engine speed experiment 02 — DO NOT MERGE

**Experimentální Draft.** Tento PR a jeho experimentální cílová větev slouží k měření. Případná produkční změna projde samostatným PR a kontrolou vlastníka.

- Repozitář `Jasmetk0/squash-tour-beta`
- Tvoje pracovní větev `experiment/engine-speed-20261203-02`
- Experimentální cíl PR `experiment/engine-speed-20261203-baseline`
- Společný výchozí commit z `buuk` `be945627247998984b065050d9f473dd9bd172cd`

## Zadání

Sám si vyber, kde hledat největší rychlostní nebo paměťový průlom. Můžeš změnit algoritmus, datový model nebo přepsat celý subsystém. Začni vlastní hypotézou a ověř ji funkčním prototypem. K volbě směru použij vlastní profilování; výsledky ostatních experimentů si nech na společné vyhodnocení.

Přečti `AGENTS.md` a části Masteru a testovací metodiky vztahující se k cestě, kterou vybereš. Pracuj jen na své pracovní větvi a aktualizuj tento Draft. Výchozí větev, běžné PR, #1979, #1980 a ATP balíčky ponech v jejich vlastním pracovním proudu. Draft ponech otevřený bez auto-merge. Žádné zásahy do sdílených CI workflow nebo spuštění nočních matic kvůli tomuto pokusu.

## První kolo

1. Vyber skutečný bottleneck a co nejkratší opakovatelný případ, ve kterém se dá pozorovat. Použij existující harness nebo snapshot, pokud je dostupný. Zaznamenej co přesně případ měří a kolik práce se skutečně provedlo.
2. Udělej jednu funkční variantu, i kdyby vyžadovala velký přepis. První benchmarky dělej krátké a lokálně, kde je to možné. Pokud potřebuješ hostovaný běh, použij krátkou cílenou diagnostiku. Přípravný commit sám o sobě spouští jen existující GitHub kontroly podle pravidel repozitáře.
3. Porovnej A/B na stejném stroji, se stejnými vstupy, seedy a počátečním stavem. Uveď commity, příkazy, počet opakování, wall time, CPU, peak RSS a shodu ověřitelných výstupů. Započti přípravu potřebnou pro rychlou cestu. Pokud prototyp zjednodušil výsledky, přesunul práci nebo používá jiný formát, popiš přesný rozdíl a označ měření za omezený experiment.
4. Výsledek připiš do popisu PR nebo tohoto souboru. Uveď, co prokazuje a kde zatím chybí důkaz. Velký přínos navrhni k reálné integraci se zachováním sportovních pravidel, determinismu, správné historie a obnovitelnosti Save. Za zmínku stojí i ověřený negativní výsledek.

Stav při založení: připravené zadání a větev. Prototyp a měření čekají na řešitele.


## Výsledek kola 1 — 3. 12. 2026: allocation-free RunCalendar.ordinal

**Omezený, pozitivní doménový experiment; DO NOT MERGE.** Není to prokázané zrychlení celé sezony. Zkoumaná hypotéza: základní kalendářní primitivum opakovaně vytváří celý frozen RunCalendarPosition pouze kvůli validaci, přestože volající potřebuje jen elapsed ordinal. Skutečný produkční spotřebitel je např. `domain/rankings/calendar_official.py` (validace vstupů, Best N, validace snapshotu); jeho podíl na reálném end-to-end běhu zde nezměřen. Existující `scripts/profile_native_official_ranking.py` je následná integrační cesta.

Přečteny AGENTS.md, Master §§17.4, 18.1, 31.18 a docs/PRE_ALPHA_TEST_POLICY.md. Beze změny sportovních pravidel, časové osy, RNG, formátu dat, historie, Save či veřejných API. Prototyp ponechává stejnou validaci sezony, týdne, přesného int typu (včetně odmítnutí bool a podtříd) i text výjimek a přímo vrací původní aritmetický ordinal. Žádná nová cache, závislost, změna alokace výsledků nebo CI. První varianta se sdíleným novým validačním helperem měla v jednom kontrolním páru zpomalení celé konverze 224.7 → 244.2 ms, proto byla nahrazena variantou se záměrně duplikovanou jednoduchou kontrolou týdne; regresní test zajišťuje její ekvivalenci. Cesta season_to_calendar v konečné variantě zůstává beze změny.

### Reprodukovatelnost a rozsah

- A: výchozí commit `be945627247998984b065050d9f473dd9bd172cd`, blob run_calendar.py `ec92f8b3fbe46ac409b51609d25d37febe3e4de6`.
- B: commit obsahující tento report, změřený blob run_calendar.py `63107bd03bb2cad838fa84f213cbd2a5d7f237f5`. Nezaměňovat první vyřazenou variantu s B.
- Lokální Linux x86_64, AMD EPYC 9V74, CPython 3.13.5, 5 viditelných logických CPU, stejný stroj pro A i B, jeden proces/jedno vlákno pro každý pokus, bez cProfile u časování. Git clone nedostupný (DNS); oba potřebné zdrojové moduly byly obnoveny z GitHub konektoru a jejich Git blob SHA ověřeny proti repozitáři (season_labels.py `56d25b03f48ff76942b63a2020a27b1a5e99b0c2`). Lokální běh tedy používá skutečný, byte-identický doménový zdroj, nikoli náhradní implementaci; neobsahuje celý runtime.
- FAX W61/O37, 50 sezon, přesně 100 průchodů každým z 3 050 validních týdnů = 305 000 volání na proces. Deterministické vstupy, žádná RNG ani seed. Stejná příprava jedné instance kalendáře, stejná suma výsledků, žádné předpočítání, žádné zahřívání nebo přesunutí práce mimo měřený úsek. Import, načtení zdroje a konstrukce stejného fixture jsou mimo wall/CPU v obou případech; RSS je high-water celého procesu (KiB), ne množství krátkodobých alokací.
- 7 opakování každé kombinace cesty a varianty, čerstvé procesy, střídání AB/BA; reportuje se medián. Profilování samostatně.
- Lokálně použit příkaz s `--source baseline_full.py` pro A (blob přesně ověřen), bez parametru pro B. Na úplném checkoutu B lze reprodukovat z Git historie:
```sh
BASE=be945627247998984b065050d9f473dd9bd172cd
for operation in ordinal position; do
  for i in 1 2 3 4 5 6 7; do
    if [ $((i % 2)) -eq 1 ]; then
      python scripts/benchmark_calendar_ordinal_experiment02.py --operation "$operation" --ref "$BASE"
      python scripts/benchmark_calendar_ordinal_experiment02.py --operation "$operation"
    else
      python scripts/benchmark_calendar_ordinal_experiment02.py --operation "$operation"
      python scripts/benchmark_calendar_ordinal_experiment02.py --operation "$operation" --ref "$BASE"
    fi
  done
done
python scripts/benchmark_calendar_ordinal_experiment02.py --ref "$BASE" --profile
python scripts/benchmark_calendar_ordinal_experiment02.py --profile
PYTHONPATH=src python -m pytest -q tests/domain/calendar/test_ordinal_experiment02.py
```

### Výsledek

| Operace | Wall A (s) | Wall B (s) | CPU A (s) | CPU B (s) | Peak RSS A/B (KiB) | Výsledek |
|---|---:|---:|---:|---:|---:|---|
| ordinal | 0.239081 | 0.053455 | 0.239075 | 0.053462 | 96664 / 96652 | 4.47×, −77.64 % |
| season_to_calendar (kontrola) | 0.238425 | 0.236620 | 0.238429 | 0.236624 | 96664 / 96652 | bez prokázané regrese či přínosu |

Shoda kontrolních součtů: ordinal 464972500, position 9455000 ve všech 28 procesech. Peak RSS prakticky stejný; žádné tvrzení o snížení peak paměti Runu. cProfile A: 305000 volání ordinal, 305000 season_to_calendar, 305000 konstruktorů pozice (0.155 s self), celkem 1525004 volání / 0.556 s. B: žádná konstrukce pozice, 915004 volání / 0.186 s. Profilované časy nejsou použity ve speedupu.

Surové výsledky v pořadí opakování (wall s, CPU s, peak RSS KiB):
```text
ordinal A: (0.243110,0.243113,96664), (0.239081,0.239075,96704), (0.244681,0.244658,96668), (0.236089,0.236093,96664), (0.245205,0.245209,96664), (0.234459,0.234463,96512), (0.236252,0.236225,96664)
ordinal B: (0.056713,0.056722,96652), (0.053158,0.053165,96652), (0.056944,0.056945,96656), (0.051742,0.051750,96652), (0.052401,0.052408,96648), (0.053455,0.053462,96668), (0.055209,0.055217,96652)
position A: (0.223487,0.223131,96788), (0.249131,0.248722,96664), (0.221914,0.221907,96796), (0.270842,0.269365,96664), (0.248683,0.248679,96660), (0.228153,0.228157,96664), (0.238425,0.238429,96668)
position B: (0.225477,0.224526,96652), (0.229624,0.229587,96652), (0.244890,0.244442,96652), (0.248918,0.248903,96660), (0.231348,0.231353,96652), (0.236620,0.236624,96652), (0.255578,0.255578,96656)
```

### Validace a hranice závěru

11/11 cílených lokálních pytest případů prošlo (0.08 s; izolovaný source tree, marker pr_critical registrován parametrem -o). Pokryto 9163 validních pozic na W1/W7/W52/W61/W80, legacy a extended clock, 45 invalidních kombinací včetně shody textu výjimek, test zakazuje konstrukci pozice na ordinal cestě. Žádný nový balíček ani změna licencí. Lokálně nespouštěny kompletní stávající testy, skutečný ranking, HTTP/SQLite, Save, restart nebo sezona, protože kompletní checkout není dostupný. Draft CI případné skipy nejsou důkazem.

**Doporučení pro společné vyhodnocení:** malý, levný kandidát pro samostatné produkční PR, pouze po změření reálného native ranking stage a full simulation na stejném Saved snapshotu, s ověřením fingerprintů/byte shody a Save/restartu. Zisk v end-to-end závisí na podílu ordinal výpočtu; žádný odhad sezonního zrychlení z mikrobenchmarku. Pokud je podíl zanedbatelný, vyhodnotit jako dílčí úspěch bez zásadního dopadu. Draft ponechat otevřený bez auto-merge.


## Kolo 2 — skutečný doménový Official Ranking, 3. 12. 2026

**Pozitivní omezený experiment; DO NOT MERGE.** Měří celý skutečný `calculate_calendar_official_ranking`, nikoli native Tour service, SQLite, skutečnou sezonu či MatchEngine. Existující harness `profile_native_official_ranking.py stage` vyžaduje úplný checkout a Saved fixture, které zde stále nejsou (DNS GitHub raw nedostupné). Místo opakování mikrobenchmarku vznikl reprodukovatelný benchmark doménové cesty s deterministickou syntetickou historií.

### Metoda

- A: společný baseline `be945627247998984b065050d9f473dd9bd172cd`, clock blob `ec92f8b3fbe46ac409b51609d25d37febe3e4de6`. B: `9c07d6cdc408c8d88d0310493301c6a91892b674`, clock blob `63107bd03bb2cad838fa84f213cbd2a5d7f237f5`. Harness zamění pouze metodu ordinal načtenou z příslušného zdrojového souboru; všechny ostatní vstupy i implementace identické.
- Lokálně byte-identický plný produkční modul calendar_official.py `8032358559af4c5e51934923a328cbf64bdf499a`, replay_scope.py `9f90147694f58d2d4937df5d8ed4d508cee26f64`, run_calendar a season_labels ověřené v kole 1. Z official.py (blob `6ef1f26eedc18e5ca7583c26527687f3b9d94b89`) převzaty pouze dvě skutečně importované definice FrozenInput a OfficialRankingPolicy, nikoli celý soubor; na úplném checkoutu script importuje celý modul normálně. Lokální běh tedy není plná integrace ani úplná reprodukce všech importů produkce.
- Linux x86_64, CPython 3.13.5, Pydantic 2.13.5, stejný stroj pro obě varianty. 7 čerstvých procesů A a B v alternujícím pořadí AB/BA; seed 1982, FAX W61/O37, 1040 hráčů, 121 syntetických edic po 64 hráčích, 7744 výsledků, 16 disciplinárních nul; mixed validity, Unranked, Abandoned, retired. Cílový ordinal 121 (S2W61 při 1-based označení sezon a týdnů); předchozí snapshot z ordinal 120. Výsledných 1029 ranking rows, 3424 započtených výsledků. Fixture a předchozí snapshot identické a vytvořené mimo měřený úsek. Měří se celý výpočet včetně opětovné validace předchozího snapshotu, Best N, input fingerprintu a vytvoření/validace nového snapshotu. Výstupní serializace, hash a ověřené načtení jsou kontrola mimo časování. RSS high-water celého procesu do konce výpočtu (včetně přípravy).
- Lokální příkazy: `python scripts/benchmark_ranking_ordinal_experiment02.py --source baseline_full.py` a bez parametru B, stejný postup s `--profile`. Na úplném checkoutu (Linux):
```sh
BASE=be945627247998984b065050d9f473dd9bd172cd
for i in 1 2 3 4 5 6 7; do
  if [ $((i % 2)) -eq 1 ]; then
    python scripts/benchmark_ranking_ordinal_experiment02.py --ref "$BASE"
    python scripts/benchmark_ranking_ordinal_experiment02.py
  else
    python scripts/benchmark_ranking_ordinal_experiment02.py
    python scripts/benchmark_ranking_ordinal_experiment02.py --ref "$BASE"
  fi
done
python scripts/benchmark_ranking_ordinal_experiment02.py --ref "$BASE" --profile
python scripts/benchmark_ranking_ordinal_experiment02.py --profile
```

### Naměřeno

| Metrika (medián 7×) | A | B | Změna |
|---|---:|---:|---:|
| Celý ranking wall | 237.626 ms | 164.317 ms | −30.85 %, 1.45× |
| Celý ranking CPU | 235.934 ms | 164.319 ms | −30.35 % |
| Peak RSS | 140412 KiB | 140440 KiB | +28 KiB, šum |
| ordinal volání (samostatný profil) | 76205 | 76205 | stejné |
| season_to_calendar volání v profilu | 76205 | 0 | −76205 |

Samostatný cProfile s process_time: ordinal cumulative CPU A 0.349672 s z root 0.833582 s (~42.0 %); B 0.085876 s z root 0.452068 s (~19.0 %). Instrumentace má významný overhead (zejména při mnoha krátkých voláních) a reentrantní Pydantic validace; jde o orientační podíl profilované CPU, nikoli neinstrumentovaný podíl ani predikci end-to-end. Profily nejsou součástí výše uvedených mediánů.

Surové řádky (wall s, CPU s, peak RSS KiB):
```text
A: (0.245415,0.245352,140412), (0.269116,0.268571,140404), (0.183575,0.183577,140404), (0.208952,0.208959,140528), (0.240371,0.239427,140416), (0.237626,0.235934,140396), (0.187892,0.187897,140460)
B: (0.151466,0.151470,140528), (0.142882,0.142860,140408), (0.172659,0.170781,140396), (0.164317,0.164319,140524), (0.173556,0.173337,140392), (0.170931,0.170717,140452), (0.137006,0.136465,140440)
```

Ve všech 14 časovaných procesech shodný kompletní snapshot JSON (SHA-256 `b7704958d1208d53c8b2bcdaec745ecc1e8eb3c4c3956cb9a39c405efa5d0b14`), shodné input `c1a73278b3d4c440ddcf2b57c3d7b8b3b01d038ac9a0749ec272f4f98a999e51`, previous `c2e7a3fed45c71bbe6904e1ddc6fc1f463b7a7f37265c29fed09f1626f6041b4` a output `bf5d3e330c4e9b59b2b2c6b1bcfd0e7b1ec161ae2f8d88fe1a9b21841321a3a8` fingerprinty. 14/14 skutečných domain loader round-trip kontrol prošlo (plus oba profilované běhy), nikoli fyzický restart Saved Runu.

### Následující krok

Má-li technické vedení plný checkout a společný Saved snapshot konce týdne s Ranked Editions a 1000+ hráči, v obou oddělených worktrees A/B spustit:
```sh
python scripts/profile_native_official_ranking.py stage --input /absolute/path/to/immutable-week.db --root /absolute/path/to/unique-stage-output --repeat 3
```
Použít identické vstupní SHA-256, nepoužívat --same-scope, porovnat stage.json (ranking.best_n, celková CPU, peak RSS, preview fingerprint/body a successor checkpoint fingerprint). Samostatné stage timing není end-to-end. Pro skutečný Save/restart navazuje `measure --input ... --root ...` v každé worktree a `report ROOT_A ROOT_B`. Tyto příkazy **nebyly spuštěny**. Nečekat opakovaně na tentýž blokátor: další lokální krátká hypotéza může zkoumat kartézský průchod hráči × disciplinární nuly ve stejném ranking modulu, s vlastním scale A/B a validací odmítnutí budoucí nuly; nepovažovat jej za hotovou změnu ani za bottleneck celé sezony bez důkazu.

Produkční zdroj v kole 2 beze změny. Výsledek dokládá, že úspora primitiva přechází do skutečného doménového výpočtu rankingu, ne že celá sezona zrychlí o 31 %. Draft zachován.


## Kolo 3 — index disciplinárních nul (3. 12. 2026)

**Pozitivní zátěžový experiment, smíšený výsledek při nízké zátěži. DO NOT MERGE.** Původní skutečná doménová cesta pro každého hráče znovu validuje datum každé již ověřené disciplinární nuly. Pro P hráčů a Z nul má samotný průchod P×Z kontrol. Nová varianta ověřuje každou nulu jednou, rozděluje aktivní nuly podle player_id a kanonicky řadí jen jednotlivé skupiny: O(P+Z+sum(k log k)) včetně vyhledávání a řazení, mimo ostatní výpočet rankingu. Zachována validace duplicity, rozsahu, scope, expirace, budoucnosti i u neklasifikovaných hráčů, pořadí zero_id, Best N a kanonické fingerprinty. Žádné nové pravidlo či persistentní cache.

### Metoda

A = HEAD před kolem 3 `60b8e817b50678f1b16657e6c1659c8a8a09f944`, ranking blob `8032358559af4c5e51934923a328cbf64bdf499a`. B = commit s tímto reportem, ranking blob `54d4948dba5334006945a8e3e509e45a1c965f95`. Obě varianty mají stejný optimalizovaný clock blob `63107bd03bb2cad838fa84f213cbd2a5d7f237f5` (izoluje dodatečný efekt kola 3, nikoli kumulativní efekt). Lokální zdrojový strom z kola 2, stejné omezení importu official.py (pouze přesné použité definice); nejde o úplný checkout nebo API.

Harness načte skutečnou funkci z přesného blobu přes AST do stejných globals/DTO/helperů, předchozí snapshot připravuje aktuální doménová cesta mimo měření. Fixture z kola 2 (seed 1982, 1040 hráčů, 7744 výsledků, FAX W61); mění jen aktuální syntetické nuly 0/16/128/512 s mixem expirovaných a aktivních, předchozí snapshot fixní. 5 čerstvých procesů každé varianty na každou velikost, alternování AB/BA, celkem 40 časovaných běhů. Stejný Linux x86_64 stroj, CPython 3.13.5, Pydantic 2.13.5. V čase je veškeré nové indexování i celý ranking, nikoli společná příprava fixture, výstupní serializace a loader kontrola. RSS high-water včetně přípravy. Profilovací měření samostatně. Reálná frekvence disciplinárních nul v dlouhém Runu neznámá; 128/512 jsou záměrný syntetický stress, ne běžná sezona.

```sh
BASE=60b8e817b50678f1b16657e6c1659c8a8a09f944
for z in 0 16 128 512; do
  for i in 1 2 3 4 5; do
    if [ $((i % 2)) -eq 1 ]; then
      python scripts/benchmark_ranking_zeros_experiment02.py --zeros "$z" --ref "$BASE"
      python scripts/benchmark_ranking_zeros_experiment02.py --zeros "$z"
    else
      python scripts/benchmark_ranking_zeros_experiment02.py --zeros "$z"
      python scripts/benchmark_ranking_zeros_experiment02.py --zeros "$z" --ref "$BASE"
    fi
  done
done
python scripts/benchmark_ranking_zeros_experiment02.py --zeros 512 --ref "$BASE" --profile
python scripts/benchmark_ranking_zeros_experiment02.py --zeros 512 --profile
PYTHONPATH=src python -m pytest -q tests/domain/test_calendar_ranking_zeros_experiment02.py tests/domain/calendar/test_ordinal_experiment02.py
```

Lokálně místo --ref použit --source ranking_baseline_full.py (ověřený blob A); pytest v izolovaném stromu s `-o markers=pr_critical`.

### Výsledky

| Nul | Wall A ms | Wall B ms | Wall změna | CPU A/B ms | RSS A/B KiB |
|---:|---:|---:|---:|---:|---:|
| 0 | 143.169 | 140.552 | −1.83 % | 143.176 / 140.560 | 140464 / 140464 |
| 16 | 133.734 | 148.267 | +10.87 % | 133.742 / 147.883 | 140472 / 140512 |
| 128 | 182.010 | 125.190 | −31.22 % | 182.017 / 125.191 | 140916 / 140932 |
| 512 | 240.296 | 138.236 | −42.47 % | 239.733 / 138.098 | 142400 / 142392 |

Při 16 nulách medián horší, překrývající se jednotlivé časy; bez prokázaného přínosu pro malou zátěž, ani nelze prohlásit regresi za vyvrácenou. Jedna dřívější pilotní dvojice při 16 nulách byla A 171.709 ms/B 164.081 ms, nezahrnuta do předem zvolených pěti opakování. Vysoký stress pozitivní. RSS prakticky beze změny. Profily 512: ordinal 592413 → 60445 volání, přesně o (1040−1)×512 = 531968 méně; celkové profilované CPU 1.554102 → 0.454049 s, neporovnávat s neinstrumentovaným časem.

Surové řádky wall s, CPU s, peak RSS KiB:
```text
0 A: (0.168627,0.168634,140464),(0.161410,0.161412,140464),(0.135976,0.135978,140460),(0.122228,0.122215,140472),(0.143169,0.143176,140468)
0 B: (0.146996,0.146969,140464),(0.142094,0.141845,140464),(0.116835,0.116825,140424),(0.140552,0.140560,140352),(0.133179,0.132910,140468)
16 A: (0.157201,0.157208,140540),(0.127023,0.127030,140464),(0.166768,0.166762,140460),(0.124170,0.124177,140528),(0.133734,0.133742,140472)
16 B: (0.148267,0.147883,140660),(0.141954,0.141471,140508),(0.137343,0.137316,140428),(0.148364,0.148370,140512),(0.168358,0.165459,140536)
128 A: (0.202391,0.202375,140916),(0.148010,0.147992,140948),(0.184385,0.184298,140908),(0.182010,0.182017,140916),(0.168248,0.168237,140916)
128 B: (0.158637,0.158635,140976),(0.120571,0.120573,140932),(0.125190,0.125191,140932),(0.123107,0.123115,140924),(0.135489,0.135342,140804)
512 A: (0.246374,0.246380,142416),(0.240296,0.239733,142392),(0.231782,0.231736,142400),(0.261573,0.261430,142344),(0.230910,0.230412,142464)
512 B: (0.137341,0.137334,142392),(0.158320,0.158226,142468),(0.138236,0.138098,142224),(0.157369,0.157227,142388),(0.134814,0.134472,142396)
```
Shoda kompletního JSON SHA-256, input/previous/output fingerprintů v rámci každé skupiny A/B 10/10 (40/40 celkem), skutečný loader round-trip 40/40. V každé skupině 1029 řádků, 3424 counted results, 0/12/95/380 aktivních klasifikovaných nul. SHA-256 kompletního snapshot JSON:
- 0: `4f836b8b41f2367fd23f1622a15fa2f9ad03cb515b04de53170ed9da31aae549`
- 16: `13adf264ea9401514c435ad2640611b709962cfbe6eb9a2b6f3e3c76309f65af`
- 128: `e0aaa1201c5e52c6a0697a443e7312cfe7aaa130085483360373888034adb0b5`
- 512: `788447cae729c0c3d2b492446e7bfdd002d8389a2e32684c2b830f5cba1ab95a`

23/23 lokálních cílených pytest případů (12 nových + 11 z kola 1) prošlo v 0.10 s. Pokryty empty/no-zero, exact expiry, active at target, více nul blokuje Best N, kanonické pořadí při permutaci, future zero i pro retired/new, duplicate/foreign/unknown a neplatné hodiny. Stále bez native Tour/SQLite/Save/restart důkazu.

### Další krok

Nesčítat procenta kol 2 a 3 ani je nepřenášet na celou sezonu. Před produkčním návrhem potvrdit nulovou či nízkou zátěž delším párovým A/B na stejném stroji a zjistit reálné množství nul v dostupném Saved fixture; případný praktický přínos posoudit až podle toho. Jestliže je typická zátěž zanedbatelná, nepovažovat index za prioritní produkční optimalizaci. Další nezávislá hypotéza bez checkoutu: profil Pydantic validace předchozího snapshotu a opakovaných ordinalů při výsledkovém profilu; nevypínat validaci ani nevynechávat historii. Draft zůstává izolovaný.


## Kolo 4 — lokální memoizace ordinalů (3. 12. 2026)

**NEGATIVNÍ / neprůkazný časový přínos; prototyp vyřazen z aktivní cesty. DO NOT MERGE.** Hypotéza: opakované převody stejných týdnů při kalkulaci a validaci předchozího i nového snapshotu by mohly být levnější s lokálním memo. Prototyp používá jednu lokální cache na každé jednotlivé volání kalkulace nebo snapshot validatoru, max. 4096 položek, výhradně úspěšné striktní převody, exact-int check před hashováním (nepřipustí bool, float, nehashovatelné model_construct hodnoty). Žádný persistentní či globální stav. Původní validace a opětovná deserializace snapshotu zůstávají. 

- A: `9c20aff30ea9336e170f18db5ace6012a982aea1`, ranking blob `54d4948dba5334006945a8e3e509e45a1c965f95`.
- B (archivovaný prototyp): `96f524348db2e2493d331c713facb98bd6ba9dc2`, ranking blob `92e82e37c9a8c9882f5b3a0961fc63905c4ee7c5`. Benchmark načítá celý zvolený modul v izolovaném namespace (včetně jeho DTO a validatorů), stejný optimalizovaný clock v A/B. Lokální source tree jako v kole 2/3 (official.py pouze dvě přesně převzaté definice), ne plný checkout. Git SHA ověřeny.
- Stejný Linux x86_64, CPython 3.13.5, Pydantic 2.13.5. Fixture jako kolo 2: seed 1982, 1040 hráčů, 7744 výsledků, 16 nul, 1029 rows, 3424 counted results. Předchozí snapshot připraven každou variantou mimo měření; identické previous fingerprinty potvrzeny. Měří se kompletní doménová kalkulace a obě validace, včetně vytvoření lokálních cache. Loader round-trip mimo timing. RSS whole-process high-water. 9 čerstvých procesů na variantu, AB/BA střídavě; pilotní dvojice nezahrnuta. Samostatné profily.

| Metrika | A | B | Změna |
|---|---:|---:|---:|
| Wall medián | 145.535 ms | 162.410 ms | +11.59 % |
| CPU medián | 145.535 ms | 162.408 ms | +11.59 % |
| Peak RSS KiB | 140536 | 140532 | šum |
| RunCalendar.ordinal volání (profil) | 59581 | 242 | −99.59 % |
| Celková profilovaná CPU | 0.410165 s | 0.362252 s | −11.68 % (instrumentace) |

Při cProfile 59581 volání _ordinal/ordinal v A versus 59581 volání memo closure v B, skutečný clock pouze 242×. Profilované zrychlení se však v neinstrumentovaných měřeních nepotvrdilo. Časy kolísají, nelze tvrdit robustní regresi ani přínos; dodatečná cache má vlastní cenu. **Nepřijmout tuto variantu do produkčního návrhu.** 

Surové řádky wall s, CPU s, peak RSS KiB:
```text
A: (0.154674,0.154342,140536),(0.141601,0.141455,140424),(0.169788,0.169794,140468),(0.156040,0.155853,140544),(0.134409,0.134165,140548),(0.187141,0.187136,140448),(0.145535,0.145535,140548),(0.142207,0.142208,140396),(0.119232,0.119238,140560)
B: (0.123566,0.123417,140432),(0.134611,0.134375,140568),(0.166451,0.166394,140564),(0.181563,0.180995,140440),(0.165009,0.165016,140556),(0.199184,0.199163,140532),(0.162410,0.162408,140432),(0.128057,0.128065,140560),(0.130929,0.130935,140488)
```

18/18 identické kompletní snapshot JSON (SHA-256 `b7704958d1208d53c8b2bcdaec745ecc1e8eb3c4c3956cb9a39c405efa5d0b14`), shodné input/previous/output fingerprinty a loader round-trip. 33/33 cílených lokálních pytest případů (10 nových, 23 předchozích) v 0.12 s na prototypu; malformed data po naplnění cache, oddělení kalendářů a horizontů, cap, odmítnutí korupce předchozího snapshotu. Bez native Tour/SQLite/Save/restart důkazu.

Reprodukce v checkoutu reportu (benchmark zachován; oba prototypy přímo z historie):
```sh
A=9c20aff30ea9336e170f18db5ace6012a982aea1
B=96f524348db2e2493d331c713facb98bd6ba9dc2
for i in 1 2 3 4 5 6 7 8 9; do
  if [ $((i % 2)) -eq 1 ]; then
    python scripts/benchmark_ranking_week_memo_experiment02.py --ref "$A"
    python scripts/benchmark_ranking_week_memo_experiment02.py --ref "$B"
  else
    python scripts/benchmark_ranking_week_memo_experiment02.py --ref "$B"
    python scripts/benchmark_ranking_week_memo_experiment02.py --ref "$A"
  fi
done
python scripts/benchmark_ranking_week_memo_experiment02.py --ref "$A" --profile
python scripts/benchmark_ranking_week_memo_experiment02.py --ref "$B" --profile
# Testy v samostatném checkoutu B:
PYTHONPATH=src python -m pytest -q tests/domain/test_calendar_ranking_week_memo_experiment02.py tests/domain/test_calendar_ranking_zeros_experiment02.py tests/domain/calendar/test_ordinal_experiment02.py
```
Lokálně A přes --source ranking_round3_full.py, B bez parametru před obnovou zdroje, pytest s -o markers=pr_critical.

Po tomto negativním výsledku obnovit aktivní ranking blob z kola 3 a archivovat prototyp s jeho testy v předchozím commitu. Další kolo nezávislá hypotéza: změřit cenu kanonické serializace a fingerprintu vstupů a ověřit byte-identickou variantu s omezením dočasných reprezentací; nevypínat ověřování předchozího snapshotu, neměnit formát, nepřidávat závislost. Pokud není přínos, odmítnout. 


## Kolo 5 — dávkový kanonický input fingerprint (3. 12. 2026)

**Pozitivní doménový experiment s delší historií. DO NOT MERGE.** Původní výpočet sestavuje všechny model_dump dictionaries, potom celý kanonický JSON a jeho UTF-8 bytes najednou. Prototyp ponechává úplný kanonický pořádek klíčů, pořadí všech vstupů a identické json.dumps nastavení (sort_keys=True, separators=(",", ":"), výchozí ensure_ascii=True), ale posílá SHA-256 jednotlivé části JSON a dávky po 128 záznamech. Prázdné pole i volitelný klíč disciplinary_zeros se serializují přesně jako dříve. Žádné vynechané historické výsledky, žádná změna fingerprint schema, žádná nová závislost. V paměti zůstává řazený seznam referencí O(N), dávka omezuje pouze dočasné slovníky/JSON. Snapshot fingerprint a opětovná validace previous snapshotu jsou nedotčené.

### Metoda a reprodukce

- A: 80191df8a2b006916c7a578a11b48e9dfaa2562d, ranking blob `54d4948dba5334006945a8e3e509e45a1c965f95`; B: commit tohoto reportu, blob `23946064fcdeb3a5bd995d8e91db12b22dc80f9c`. Obě varianty mají stejný clock a index nul z kola 3. Změřené zdrojové bloby ověřeny. Stejné lokální prostředí jako kola 2–4 (Linux x86_64, CPython 3.13.5, Pydantic 2.13.5, pouze importované přesné definice FrozenInput a OfficialRankingPolicy z official.py).
- Benchmark načítá celý skutečný modul A/B včetně jeho DTO a validatorů přes harness kola 4. Seed 1982, 1040 hráčů, 16 nul, W61. Základní 7744 výsledků; delší syntetický vstup 25216 výsledků (7 dodatečných kopií 2496 starých expirovaných výsledků s jedinečným edition_id; scale=8 neznamená osminásobek celkového vstupu). Výsledky navíc jsou plnohodnotnou součástí input proof, neovlivní Best N. Fixture, předchozí snapshot a rozšíření historie mimo měřený úsek. Čas zahrnuje celý ranking a přípravu nového fingerprintu; výstupní loader kontrola mimo časování.
- 7+7 neinstrumentovaných běhů na velikost, alternování AB/BA, fresh processes. Samostatně 2+2 tracemalloc běhy na velikost, trace start těsně před kalkulací a stop po ní; trace peak je Python-tracked allocations během kalkulace, ne celková RSS. Čas a RSS instrumentovaných běhů neporovnávat s neinstrumentovanými. Pilotní dvojice nezahrnuta. RSS high-water celého procesu včetně fixture do konce kalkulace.

```sh
A=80191df8a2b006916c7a578a11b48e9dfaa2562d
for scale in 1 8; do
  for i in 1 2 3 4 5 6 7; do
    if [ $((i % 2)) -eq 1 ]; then
      python scripts/benchmark_ranking_fingerprint_experiment02.py --scale "$scale" --ref "$A"
      python scripts/benchmark_ranking_fingerprint_experiment02.py --scale "$scale"
    else
      python scripts/benchmark_ranking_fingerprint_experiment02.py --scale "$scale"
      python scripts/benchmark_ranking_fingerprint_experiment02.py --scale "$scale" --ref "$A"
    fi
  done
  python scripts/benchmark_ranking_fingerprint_experiment02.py --scale "$scale" --memory --ref "$A"
  python scripts/benchmark_ranking_fingerprint_experiment02.py --scale "$scale" --memory
  python scripts/benchmark_ranking_fingerprint_experiment02.py --scale "$scale" --memory
  python scripts/benchmark_ranking_fingerprint_experiment02.py --scale "$scale" --memory --ref "$A"
done
PYTHONPATH=src python -m pytest -q tests/domain/test_calendar_ranking_fingerprint_experiment02.py tests/domain/test_calendar_ranking_zeros_experiment02.py tests/domain/calendar/test_ordinal_experiment02.py
```
Lokálně --source ranking_round3_full.py místo --ref, pytest -o markers=pr_critical.

### Naměřeno

| Historické výsledky | Wall A/B ms | Wall změna | CPU A/B ms | Peak RSS A/B KiB | RSS změna |
|---:|---:|---:|---:|---:|---:|
| 7744 | 143.950 / 132.415 | −8.01 % | 143.956 / 131.855 | 140684 / 137744 | −2.09 % |
| 25216 | 429.864 / 248.164 | −42.27 % | 424.379 / 248.168 | 187696 / 158988 | −15.29 % |

Samostatný tracemalloc: 7744 výsledků peak 19478322 → 13941035.5 bytes (−28.43 %), 25216 výsledků 42072453 → 15072429 bytes (−64.18 %). Ve větším scénáři neinstrumentovaná RSS −28708 KiB (−28.04 MiB), výrazný přínos. Malý scénář časově kolísá, nepovažovat −8 % za přesný garantovaný přínos; velký scénář všech 7 B rychlejší než nejrychlejší A.

Surové neinstrumentované řádky (wall s, CPU s, peak RSS KiB):
```text
7744 A: (0.194767,0.193333,140680),(0.129104,0.129111,140684),(0.155031,0.155037,140688),(0.159575,0.159583,140676),(0.143950,0.143956,140660),(0.127859,0.127866,140688),(0.117294,0.117300,140696)
7744 B: (0.123612,0.123598,137736),(0.159351,0.159357,137744),(0.132415,0.131855,137688),(0.130763,0.130750,137656),(0.138269,0.138232,137780),(0.175018,0.174622,137764),(0.116472,0.116479,137768)
25216 A: (0.543578,0.543522,187688),(0.486795,0.486554,187704),(0.415388,0.415305,187708),(0.429864,0.424379,187696),(0.416294,0.416252,187688),(0.450187,0.449175,187688),(0.384952,0.384957,187696)
25216 B: (0.286984,0.286929,158952),(0.289248,0.288714,158960),(0.226587,0.226578,158988),(0.235084,0.233279,158944),(0.246441,0.246437,158996),(0.248164,0.248168,158988),(0.282284,0.281329,159008)
```
Samostatné instrumentované řádky (wall s, CPU s, RSS KiB, traced peak bytes):
```text
7744 A: (0.703915,0.703252,152488,19478345),(1.031342,1.030787,152468,19478299)
7744 B: (0.737474,0.736699,143112,13941058),(0.839791,0.839220,143128,13941013)
25216 A: (1.673068,1.672970,206008,42072453),(1.713578,1.712948,206000,42072453)
25216 B: (1.317730,1.314724,164392,15072429),(1.338684,1.336527,164340,15072429)
```
36/36 loader kontrol prošlo, kompletní snapshot JSON a input/previous/output fingerprinty identické v každé velikosti A/B. SHA-256 JSON 7744: `b7704958d1208d53c8b2bcdaec745ecc1e8eb3c4c3956cb9a39c405efa5d0b14`; 25216: `1ede6916637e2c4d665028cabb53331b3457b65fedac2bedaaef51030eb1efb0`. 38/38 cílených lokálních pytest případů prošlo (15 nových + 23 aktivních předchozích; 0.30 s). Testy porovnávají starý kanonický hash pro 0/1/127/128/129/256/257 prvků, s/bez nul, permutace, Unicode včetně astrálních znaků a escapování, velká int, None, prázdné vstupy.

### Další krok

Výsledek se týká pouze doménového rankingu na syntetické historii, nikoli end-to-end simulace, Save nebo restartu. Úplný checkout a Saved fixture stále chybí. Před integrací ověřit stage/measure z kola 2 a reálnou distribuci historie. Další nezávislý experiment: stejný princip bounded canonical hash pro velký output snapshot fingerprint (nyní _hash(self.model_dump(mode="json"))), s plným zachováním všech klíčů, snapshot validation/loaderu a porovnáním skutečné úspory. Zvlášť změřit varianty bez replay scope a s jeho existujícím memo; nepřidávat globální cache. Případná produkční integrace v odděleném PR.


## Kolo 6 — dávkový output snapshot fingerprint (3. 12. 2026)

**Paměťový kandidát, smíšený časový výsledek; DO NOT MERGE.** Prototyp ponechává stávající identity_value/replay_value_scope, hash algoritmus, pořadí klíčů a řádků, JSON serializer i validation/loader. Místo úplné materializace model_dump nejdřív serializuje header bez rows, potom 128 řádků najednou přes původní snapshot field serializer (model_copy pouze pro omezenou serializaci, nikoli nová autoritativní snapshot data), a hash průběžně aktualizuje. Pro podtřídy a unchecked non-tuple rows používá původní serializer. Riziko budoucí změny model serializeru musí krýt canonical parity test. Žádné oslabení validace, žádná změna persistence ani nová cache.

A = `8c743bf2ef7bccef0191b124cf71999f1a54a0df`, ranking blob `23946064fcdeb3a5bd995d8e91db12b22dc80f9c`; B = commit s reportem, blob `8e308dd3fa0f6db5084d9971b83fe9bf95c49dac`. Stejné změny kol 1/3/5 v obou. Linux x86_64, CPython 3.13.5, Pydantic 2.13.5, izolovaný source tree jako kolo 5. Úplný checkout chybí, official.py obsahuje přesné importované dvě definice, ne celý soubor. A/B načítá plný zvolený ranking modul. Syntetický seed 1982, základ fixture kola 2; 1029 rows/3424 counted results, nebo 3087/10272 při scale=3. Rozšíření kopíruje klasifikované řádky s unikátními hráči, přemapuje zero_id a player_id v counted results, seřadí body a přepočte rank; provede skutečnou validaci JSON. Není skutečně odsimulovanou historií 3000 hráčů, původní input proof zůstává fixture; měří se serializer výstupu, ne autorita tohoto rozšířeného vstupu. 

Na scénář 5+5 neinstrumentovaných fresh-process běhů střídavě AB/BA; 2+2 samostatné tracemalloc běhy na scénář. Pilot mimo data. Příprava a validace fixture mimo čas, loader a legacy hash kontrola po časování. První výpočet fingerprintu bez scope (cold) nebo v novém replay_value_scope (replay). Replay poté samostatně měří 1000 opakovaných čtení stejného objektu s existujícím memo a kontrolou rovnosti. RSS high-water celého procesu zahrnuje přípravu rozsáhlého fixture a může zakrýt nižší dočasnou alokaci samotného hashe; tracemalloc zahájen až před hashem, nikoli před přípravou. Časy instrumentovaných běhů nepoužívat jako běžný timing.

| Scénář | Cold wall A/B ms | CPU A/B ms | Peak RSS A/B KiB | Traced peak A/B bytes |
|---|---:|---:|---:|---:|
| 1029 rows bez scope | 15.457 / 17.879 (+15.67 %) | 15.466 / 17.886 | 140940 / 140900 | 4706097 / 889774 (−81.09 %) |
| 3087 rows bez scope | 48.556 / 47.021 (−3.16 %) | 48.568 / 46.866 | 184168 / 183784 | 14159041 / 1074920 (−92.41 %) |
| 3087 rows první hash v replay | 49.547 / 45.808 (−7.55 %) | 49.558 / 45.815 | 183804 / 183784 | 14159513 / 1075144 (−92.41 %) |

1000 warm replay reads median wall 0.304 → 0.290 ms, CPU 0.303 → 0.289 ms; stejný memo mechanismus, rozdíl zanedbatelný. Při větším scénáři samotný hash tracked peak o ~12.48 MiB menší, nikoli prokázaná RSS úspora celého procesu. Malý snapshot všech pět B pomalejší než nejpomalejší A; neoznačovat za obecné zrychlení. Větší scénář jen mírný a variabilní časový efekt, replay A jeden outlier 132 ms zachován. Kandidát ponechán v izolovaném Draftu kvůli tracked-memory výsledku, nikoli schválen pro produkci; před návrhem ověřit threshold/hybrid nebo zamítnout, pokud RSS v reálném běhu neklesá.

Raw wall s, CPU s, peak RSS KiB (5+5 bez instrumentace):
```text
1 cold A: (0.015189,0.015198,141196),(0.014168,0.014176,140920),(0.015566,0.015575,141180),(0.015457,0.015466,140940),(0.015705,0.015713,140920)
1 cold B: (0.019764,0.019773,140932),(0.017380,0.017388,140884),(0.017879,0.017886,140900),(0.017010,0.017017,140888),(0.018041,0.018049,140916)
3 cold A: (0.051037,0.051048,184168),(0.046818,0.046827,184172),(0.061104,0.061006,184180),(0.048556,0.048568,184168),(0.048428,0.047835,184140)
3 cold B: (0.047228,0.047236,183776),(0.043593,0.043601,183784),(0.047021,0.046866,183776),(0.043089,0.043091,183784),(0.049570,0.049580,183796)
3 replay A: (0.132404,0.132291,183792),(0.048571,0.048521,183800),(0.051757,0.051768,183804),(0.049272,0.049283,183808),(0.049547,0.049558,184184)
3 replay B: (0.044143,0.044144,183784),(0.046067,0.046074,183772),(0.045808,0.045815,183784),(0.043746,0.043753,183792),(0.049766,0.049774,183784)
warm replay A (wall,CPU): (.000304,.000303),(.000318,.000317),(.000300,.000299),(.000324,.000322),(.000301,.000300)
warm replay B (wall,CPU): (.000278,.000278),(.000284,.000283),(.000611,.000557),(.000290,.000289),(.000292,.000291)
```
Samostatné traced raw (wall s,CPU s,RSS KiB,peak bytes):
```text
1 cold A: (0.123218,0.123227,140932,4706097),(0.114149,0.114153,141056,4706097)
1 cold B: (0.112222,0.112229,140924,889774),(0.131877,0.130034,140932,889774)
3 cold A: (0.360184,0.358895,184304,14159041),(0.351851,0.351688,183812,14159041)
3 cold B: (0.373584,0.369698,183780,1074920),(0.327807,0.327814,183788,1074920)
3 replay A: (0.404344,0.404347,184292,14159513),(0.347548,0.347554,183792,14159513)
3 replay B: (0.335916,0.335909,183788,1075144),(0.368418,0.368414,183796,1075144)
```

42/42 legacy canonical hash parity, JSON SHA-256 parity v rámci scénáře i skutečný loader round-trip. Fingerprint / JSON SHA-256: scale 1 `1578564a66d97f70fad053a95f265c7fbe1909c9ba4043f13886319c8720d7b3` / `2f7225bae3eba1f7193d78ef5d05a6e78ad06fa381fba6df5062220bb46f4658`; scale 3 v obou režimech `2d7a1edb8cfbf5e2404f4119255f2dbd5599e52dd0bb0bbe1193a93c6befc286` / `f43ff0cf3ae21f37bcea54a119d88dc9a5e5df3cad09dbfc787aed0bdbdbfb73`. 45/45 cílených lokálních pytest případů (7 nových, 38 předchozích), 0.26 s; 1 očekávaný Pydantic warning při záměrně unchecked list rows. Testy: empty/1/127/128/129/257 rows, Unicode a control escaping, zero, nested data, replay, mismatch rejection, subclass/unchecked fallback. Native Tour/SQLite/Save/restart neprovedeny.

Reprodukce v checkoutu B:
```sh
A=8c743bf2ef7bccef0191b124cf71999f1a54a0df
for spec in '1 cold' '3 cold' '3 replay'; do
  set -- $spec
  for i in 1 2 3 4 5; do
    if [ $((i % 2)) -eq 1 ]; then
      python scripts/benchmark_ranking_snapshot_hash_experiment02.py --scale "$1" --mode "$2" --ref "$A"
      python scripts/benchmark_ranking_snapshot_hash_experiment02.py --scale "$1" --mode "$2"
    else
      python scripts/benchmark_ranking_snapshot_hash_experiment02.py --scale "$1" --mode "$2"
      python scripts/benchmark_ranking_snapshot_hash_experiment02.py --scale "$1" --mode "$2" --ref "$A"
    fi
  done
  python scripts/benchmark_ranking_snapshot_hash_experiment02.py --scale "$1" --mode "$2" --memory --ref "$A"
  python scripts/benchmark_ranking_snapshot_hash_experiment02.py --scale "$1" --mode "$2" --memory
  python scripts/benchmark_ranking_snapshot_hash_experiment02.py --scale "$1" --mode "$2" --memory
  python scripts/benchmark_ranking_snapshot_hash_experiment02.py --scale "$1" --mode "$2" --memory --ref "$A"
done
PYTHONPATH=src python -m pytest -q tests/domain/test_calendar_ranking_snapshot_hash_experiment02.py tests/domain/test_calendar_ranking_fingerprint_experiment02.py tests/domain/test_calendar_ranking_zeros_experiment02.py tests/domain/calendar/test_ordinal_experiment02.py
```
Lokálně --source ranking_round5_full.py místo --ref; pytest -o markers=pr_critical.

Další krok: rozhodovací A/B/C (původní full hash, bezpodmínečné dávky, hybrid pouze nad měřitelnou hranicí velikosti) s celým ranking výpočtem, včetně previous hash a oddělené paměťové špičky samotného hashování; zvážit náklady a potvrdit nebo vyřadit output kandidáta. Nenahrazovat reálný stage/measure důkaz. 


## Kolo 7 — full vs batch vs hybrid output hash, celý ranking

**Smíšený výsledek; hybrid zatím vyřazen, dávkování z kola 6 ponecháno experimentálně. DO NOT MERGE.** Hypotéza: hybrid přepínající podle počtu rankingových řádků odstraní malý-snapshot overhead, ale zachová bounded-memory vlastnost velkého snapshotu. Zvolena experimentální hranice 2048 řádků před měřením, nikoli odvozená produkční kalibrace. Počet řádků není přesná velikost payloadu (Best N a délky stringů kolísají). Žádná nová cache, formát, pravidlo či změna validace.

A = kolo 5 `8c743bf2ef7bccef0191b124cf71999f1a54a0df` (full output hash, blob 23946064fcdeb3a5bd995d8e91db12b22dc80f9c). B = kolo 6 `09758c99b1697be7697976c2032106a3904e58b0` (batch output hash, blob 8e308dd3fa0f6db5084d9971b83fe9bf95c49dac). C = archivovaný hybrid `0e5e1358760c1738fa9ecbb6a2bb7726049b61d7` (blob 0b8b1d65a00dde4e4f349c7ad54b55a3a41cc5e4). Všechny mají identický optimalizovaný clock, index nul a input fingerprint. Lokální Git blob SHA ověřeny, stejné Linux x86_64/AMD EPYC 9V74, CPython 3.13/Pydantic 2.13.5 jako předchozí kola; izolovaný source tree z kola 6, official.py obsahuje jen skutečně importované definice, nikoli celý checkout. Pokus git ls-remote znovu selhal DNS. 

### Metoda

1040 hráčů, 7744 výsledků, 1029 rows, 3424 counted results, 16 nul (seed 1982, FAX W61); scale 3 = 3120 hráčů, 23232 výsledků, 3087 rows, 10272 counted results, 48 nul. Na rozdíl od kola 6 je větší **vstup** plně rozšířen o unikátní ID hráčů, tokenů, edic a nul, předchozí snapshot přepočten skutečným algoritmem z historie do předchozího týdne. Syntetická historie, nikoli skutečně odsimulovaná sezona. Celý kalkulační čas zahrnuje revalidaci previous, previous hash, Best N, input fingerprint i snapshot validation. Navíc měřeno první čtení nového fingerprintu bez replay scope a jeho samostatná tracked memory. Total = součet obou časovaných úseků, fixture a kontrolní legacy hash, serializace a loader mimo timing. RSS whole-process high-water včetně přípravy. 6 fresh-process běhů každé varianty na velikost (všech 6 permutací pořadí A/B/C, celkem 36 plain), 2+2+2 oddělené traced běhy na velikost (12). Malý traced blok přerušen časovým limitem nástroje po 5/6 dokončených procesech, zbývající A dokončen později, žádný dokončený výsledek vynechán. Traced peak pouze hash nového snapshotu, ne celý ranking.

| Rows | Varianta | Ranking wall ms | Output hash ms | Total wall ms | Total CPU ms | Peak RSS KiB | Hash traced peak bytes |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1029 | A | 177.489 | 17.238 | 194.505 | 194.409 | 137778 | 4687797 |
| 1029 | B | 167.184 | 16.366 | 183.196 | 183.083 | 136546 | 885909 |
| 1029 | C | 148.891 | 19.292 | 175.832 | 175.841 | 137734 | 4687837 |
| 3087 | A | 622.727 | 61.912 | 684.862 | 684.142 | 202078 | 14195241 |
| 3087 | B | 600.407 | 56.863 | 656.805 | 655.666 | 197852 | 1077538 |
| 3087 | C | 593.371 | 54.712 | 643.616 | 643.309 | 197846 | 1077538 |

Mediány po sloupcích (medián součtu není součet mediánů). Velký B vs A total −4.10 %, RSS −4226 KiB (~4.13 MiB, −2.09 %), hash traced peak −92.41 %. Velký C vs A total −6.02 %, RSS −4232 KiB; C vs B total −2.01 % při identické batching cestě nad hranicí, tedy přirozený rozptyl, nikoli efekt hybridního přepínače. Malý B vs A total −5.81 %, C vs A −9.60 %, ale silně překrývající se časy (C a A mají stejnou full hash cestu); izolovaný hash C pomalejší než B, C ztrácí ~81 % tracked-memory úsporu B. Kolo 6 malý isolated timing se v tomto měření nepotvrdil jako výhoda full hashe. Nevyvozovat spolehlivou časovou výhru hybridu; jednoduchá B varianta zůstává paměťovým kandidátem. Hybrid zbytečně přidává kalibraci a větev bez doloženého přínosu, proto je archivován v historii a aktivní zdroj obnoven na B.

Raw neinstrumentované řádky v pořadí opakování (ranking wall s, output hash wall s, total CPU s, peak RSS KiB):
```text
1 A: (.179101,.015468,.194579,137796),(.196071,.021522,.217597,137804),(.133534,.018181,.151764,137760),(.185916,.016191,.201789,137816),(.139048,.016294,.155259,137756),(.175877,.018564,.194240,137704)
1 B: (.161048,.015980,.177039,136468),(.145949,.016688,.162622,136536),(.204273,.018762,.223036,136496),(.185699,.019561,.205269,136572),(.173320,.016044,.189128,136616),(.127008,.015681,.142579,136556)
1 C: (.171407,.016547,.187898,137736),(.148221,.022038,.170262,137732),(.149562,.031844,.181420,137724),(.138881,.015405,.154295,137716),(.168445,.024586,.193019,137796),(.123096,.014975,.137870,137824)
3 A: (.714184,.061864,.776032,202136),(.567100,.054714,.621466,202076),(.604469,.061959,.666049,202032),(.681565,.062559,.744080,202104),(.640984,.062312,.702234,202032),(.570348,.060414,.630742,202080)
3 B: (.649375,.066939,.715516,197856),(.689692,.058138,.747823,197912),(.620003,.058161,.677500,197848),(.555600,.055588,.608117,197872),(.580812,.054633,.633831,197824),(.539866,.049644,.588702,197832)
3 C: (.647188,.063454,.710348,197884),(.606950,.056328,.663266,197860),(.575742,.053096,.628370,197900),(.606475,.049491,.655361,197828),(.580268,.050997,.631258,197832),(.527803,.058964,.586756,197804)
```
Traced peak oba opakování každé kombinace identická (hodnoty v tabulce). 48/48 legacy canonical hash parity, JSON SHA-256, input/previous/output fingerprint parity uvnitř scénáře a loader round-trip. JSON SHA-256: scale1 b7704958d1208d53c8b2bcdaec745ecc1e8eb3c4c3956cb9a39c405efa5d0b14, scale3 abb5e85ac1f7c57b9f85ade56fd38c0c8159bea3735080d192bb3d02960b9580. 48/48 lokálních cílených pytest na C (45 předchozích + boundary 2047/2048/2049, 0.33s, jeden očekávaný unchecked list warning). C testy archivovány s prototypem, benchmark zachován.

### Reprodukce

Na checkoutu reportu, oddělené procesy; lokálně byly použity --source ranking_round5_full.py, --source ranking_round6_full.py, C bez parametru před obnovou aktivního zdroje. V kompletním checkoutu:
```sh
A=8c743bf2ef7bccef0191b124cf71999f1a54a0df
B=09758c99b1697be7697976c2032106a3904e58b0
C=0e5e1358760c1738fa9ecbb6a2bb7726049b61d7
for scale in 1 3; do
  for order in 'A B C' 'A C B' 'B A C' 'B C A' 'C A B' 'C B A'; do
    for v in $order; do
      eval "ref=\${$v}"
      python scripts/benchmark_ranking_hybrid_experiment02.py --scale "$scale" --ref "$ref"
    done
  done
  for order in 'A B C' 'C B A'; do
    for v in $order; do
      eval "ref=\${$v}"
      python scripts/benchmark_ranking_hybrid_experiment02.py --scale "$scale" --ref "$ref" --memory
    done
  done
done
# V checkoutu C:
PYTHONPATH=src python -m pytest -q tests/domain/test_calendar_ranking_hybrid_experiment02.py tests/domain/test_calendar_ranking_snapshot_hash_experiment02.py tests/domain/test_calendar_ranking_fingerprint_experiment02.py tests/domain/test_calendar_ranking_zeros_experiment02.py tests/domain/calendar/test_ordinal_experiment02.py
```

Další krok: změřit společný kumulativní efekt všech aktivních kandidátů proti skutečnému baseline `be945627247998984b065050d9f473dd9bd172cd` (včetně původního clocku, nikoli pouze původního ranking modulu s optimalizovaným clockem), na stejném fixture a s celým calculation + output hash. Připravit rozumný shortlist pro technické vedení. Native Tour/SQLite/Save/restart nejsou prokázány. Neopakovat nedostupný fixture bez nového prostředku k získání.


## Kolo 8 — kumulativní A/B všech zachovaných kandidátů

**Pozitivní standardní a populační scénář, smíšený dlouhohistorický scénář; DO NOT MERGE.** Žádné nové změny produkčního zdroje, pouze měření a shortlist. A = společný baseline `be945627247998984b065050d9f473dd9bd172cd`, clock ec92f8b3fbe46ac409b51609d25d37febe3e4de6, ranking 8032358559af4c5e51934923a328cbf64bdf499a. B = `af58a2674df2d474cd45b70f6f496ae741a334f1`, clock 63107bd03bb2cad838fa84f213cbd2a5d7f237f5, ranking 8e308dd3fa0f6db5084d9971b83fe9bf95c49dac. Ověřeno proti GitHub oběma refům a lokálním git hash-object. Clock diff obsahuje pouze ordinal změnu, harness instaluje příslušnou exact ordinal metodu před přípravou fixture a načte celý vybraný ranking modul (DTO a validátory). Obě varianty sdílejí ostatní nezměněné závislosti; lokálně official.py pouze přesně převzaté importované definice, ne celý checkout. Linux x86_64, CPython 3.13/Pydantic 2.13.5. 

Standard: 1040 hráčů, 7744 výsledků, 16 nul, 1029 rows/3424 counted. History: 1040 hráčů, 25216 výsledků, 16 nul, přidané expirované výsledky s jedinečným edition_id, předchozí snapshot přepočten **také** s rozšířenou historií (odlišné od kola 5). Population: 3120 hráčů, 23232 výsledků, 48 nul, 3087 rows/10272 counted; unikátní ID a přepočten previous jako kolo 7. Seed 1982, FAX W61. Měřeno calculation (včetně previous revalidation/hash, Best N, input fingerprint a snapshot validation) + první output fingerprint bez replay scope; fixture příprava mimo timing. Legacy canonical hash kontrola, JSON a skutečný loader round-trip mimo timing/RSS měřeného úseku. Peak RSS process high-water včetně fixture, tracemalloc start až před kalkulací a stop po prvním output hash. 5+5 neinstrumentovaných fresh-process běhů na scénář střídavě AB/BA, pilotní dvojice standard mimo data; 2+2 samostatné traced na scénář. Traced časy nepoužívat jako běžný timing. 

| Scénář | Total wall A/B ms | Wall změna | CPU A/B ms | Peak RSS A/B KiB | RSS změna | Traced peak A/B bytes |
|---|---:|---:|---:|---:|---:|---:|
| Standard | 222.590 / 149.514 | −32.83 % | 222.341 / 149.523 | 140696 / 136532 | −2.96 % | 19502403 / 10435394 (−46.49 %) |
| History | 373.040 / 389.471 | +4.40 % | 373.047 / 386.259 | 185496 / 158284 | −14.67 % | 42230021 / 12404508 (−70.63 %) |
| Population | 918.784 / 597.303 | −34.99 % | 918.711 / 597.294 | 210444 / 197876 | −5.97 % | 59024345.5 / 32717272 (−44.57 %) |

Standard a population všechny B rychlejší než nejrychlejší A; population ~1.54x. History při pořadí opakování B1 395>A1 371, B2 375<A2 385, B3 389>A3 365, B4 390>A4 382, B5 372<A5 373; tedy **3/5 párových B pomalejší**, překrývající se rozptyl. Naměřený +4.40 % wall/+3.54 % CPU neprokazuje obecné zrychlení dlouhé historie; nutná replikace a ablace. Dřívější −42.27 % v kole 5 bylo samostatné měření input hash změny vůči jinému A, na jinak připravené previous historii. Nelze slučovat ani vybírat jen příznivější číslo. RSS úspora history 27212 KiB (26.57 MiB) a tracked peak −70.63 % jsou zde pozitivní. Nepřipisovat tracked peak celé RSS nebo celé sezoně.

Raw plain (calculation wall s, output hash wall s, total CPU s, peak RSS KiB):
```text
standard A: (.208478,.014720,.223027,140796),(.208106,.014483,.222341,140696),(.192988,.015007,.207729,140696),(.222188,.014593,.236740,140748),(.170200,.015307,.185508,140692)
standard B: (.124214,.014289,.138512,136532),(.140630,.016984,.157622,136560),(.162934,.015727,.178466,136524),(.133571,.015942,.149523,136524),(.132470,.015374,.147854,136548)
history A: (.355034,.016074,.371078,185504),(.368518,.016298,.384714,185460),(.349595,.015783,.365386,185496),(.367031,.015276,.382313,185496),(.357216,.015824,.373047,185492)
history B: (.380433,.014615,.394990,158320),(.358426,.017006,.375428,158292),(.374353,.015118,.386259,158248),(.374027,.015762,.389605,158284),(.357718,.014713,.372038,158272)
population A: (.884283,.051428,.935661,210492),(.867373,.051411,.918711,210432),(.881226,.050168,.931321,210440),(.857531,.055687,.912861,210444),(.866015,.050104,.915969,210492)
population B: (.583234,.054585,.637775,197856),(.552080,.053500,.605554,197876),(.540216,.049321,.589533,197956),(.544516,.052787,.597294,197928),(.524664,.056399,.580960,197856)
```
Raw traced (calculation wall s, output hash wall s, total CPU s, RSS KiB, traced peak bytes):
```text
standard A: (.929027,.124527,1.051753,152612,19502403),(1.026828,.130762,1.157545,152568,19502403)
standard B: (.635388,.138248,.772490,141956,10435394),(.631250,.119087,.750331,141992,10435394)
history A: (1.872606,.117751,1.987786,203740,42230021),(1.905021,.118851,2.020269,203656,42230021)
history B: (1.381929,.111500,1.492830,163672,12404508),(1.399407,.122793,1.522152,163716,12404508)
population A: (3.426978,.407181,3.831147,241200,59024215),(3.417862,.411727,3.828699,241168,59024476)
population B: (2.261361,.411824,2.672551,214760,32717174),(2.125386,.388978,2.513313,214696,32717370)
```

42/42 legacy canonical hash parity, input/previous/output fingerprint a snapshot JSON SHA-256 parity uvnitř scénáře, loader round-trip 42/42. JSON SHA-256 standard b7704958d1208d53c8b2bcdaec745ecc1e8eb3c4c3956cb9a39c405efa5d0b14, history 4d02ac3af9e0c9bcf4bbbe94eae325b70eefbbd15c1754fe0c3b07c97655a96c, population abb5e85ac1f7c57b9f85ade56fd38c0c8159bea3735080d192bb3d02960b9580. 45/45 aktivních pytest v 0.24 s, jeden očekávaný unchecked list warning.

Reprodukce v checkoutu reportu:
```sh
A=be945627247998984b065050d9f473dd9bd172cd
B=af58a2674df2d474cd45b70f6f496ae741a334f1
for scenario in standard history population; do
  for i in 1 2 3 4 5; do
    if [ $((i % 2)) -eq 1 ]; then
      python scripts/benchmark_ranking_cumulative_experiment02.py --scenario "$scenario" --ref "$A"
      python scripts/benchmark_ranking_cumulative_experiment02.py --scenario "$scenario" --ref "$B"
    else
      python scripts/benchmark_ranking_cumulative_experiment02.py --scenario "$scenario" --ref "$B"
      python scripts/benchmark_ranking_cumulative_experiment02.py --scenario "$scenario" --ref "$A"
    fi
  done
  python scripts/benchmark_ranking_cumulative_experiment02.py --scenario "$scenario" --ref "$A" --memory
  python scripts/benchmark_ranking_cumulative_experiment02.py --scenario "$scenario" --ref "$B" --memory
  python scripts/benchmark_ranking_cumulative_experiment02.py --scenario "$scenario" --ref "$B" --memory
  python scripts/benchmark_ranking_cumulative_experiment02.py --scenario "$scenario" --ref "$A" --memory
done
PYTHONPATH=src python -m pytest -q tests/domain/test_calendar_ranking_snapshot_hash_experiment02.py tests/domain/test_calendar_ranking_fingerprint_experiment02.py tests/domain/test_calendar_ranking_zeros_experiment02.py tests/domain/calendar/test_ordinal_experiment02.py
```
Lokálně --source ranking_baseline_full.py --clock-source baseline_full.py pro A, aktuální lokální B bez parametru, pytest -o markers=pr_critical.

### Shortlist pro technické vedení

1. **Ordinal** — nejmenší změna, jasný mikrobenchmark a doménový přínos; deduplikovat s #1986 na základě již uvedeného potvrzení v zadání, nikdy nemergovat experimentální Draft.
2. **Input fingerprint batches** — nejlepší kandidát pro růst historie a RAM; časový efekt dlouhé historie mezi měřeními smíšený, přednostně replikovat a ablovat na shodných datech, native stage a Save/restart.
3. **Output fingerprint batches** — volitelný paměťový kandidát, menší prokázaná RSS úspora než tracked peak; vyžaduje canonical parity regression a end-to-end ověření. Hybrid vyřazen.
4. **Zero index** — algoritmicky lepší při velkém počtu nul, ale nízká zátěž smíšená; priorita podle skutečného počtu nul, ne podle syntetického stress maxima.
5. Lokální ordinal memo a hybrid nepřevádět.

Další konkrétní krok: diagnostická ablace history scénáře z kola 8, na stejném stroji v krátkých fresh-process interleaved blocích porovnat baseline, ordinal-only, ordinal+zero index, +input batches, +output batches. Všechny refy existují v historii; původní clock pouze baseline, ostatní optimized. Pokud příčina rozdílu zůstane neprůkazná, zaznamenat nejasnost, neoptimalizovat bez profilu. Úplný native Tour/SQLite/Save/restart důkaz stále chybí, příkaz stage/measure v kole 2; výsledky nejsou zrychlením celé sezony. 


## Kolo 9 — ablace dlouhé historie na pěti verzích

**Potvrzený kompromis rychlost/paměť, nikoli univerzální zrychlení. DO NOT MERGE.** Beze změny produkčního kódu. Opakování history scénáře z kola 8, přesně stejný fixture, stejný benchmark `scripts/benchmark_ranking_cumulative_experiment02.py`. Pět fresh-process opakování každé z pěti variant; pět bloků cyklického latinského čtverce ABCDE, BCDEA, CDEAB, DEABC, EABCD (každá varianta na každé pozici jednou). Celkem 25 plain měření. Linux x86_64, CPython 3.13.5, Pydantic 2.13.5. Lokální source tree jako kolo 8; official.py pouze přesně převzaté použité definice, ne celý checkout. Všechny níže uvedené source bloby porovnány proti GitHubu i git hash-object.

| Varianta | Ref | Ranking blob | Clock |
|---|---|---|---|
| A původní | be945627247998984b065050d9f473dd9bd172cd | 8032358559af4c5e51934923a328cbf64bdf499a | původní |
| B ordinal | 9c07d6cdc408c8d88d0310493301c6a91892b674 | 8032358559af4c5e51934923a328cbf64bdf499a | optimalizovaný |
| C +zero index | 9c20aff30ea9336e170f18db5ace6012a982aea1 | 54d4948dba5334006945a8e3e509e45a1c965f95 | optimalizovaný |
| D +input batches | 8c743bf2ef7bccef0191b124cf71999f1a54a0df | 23946064fcdeb3a5bd995d8e91db12b22dc80f9c | optimalizovaný |
| E +output batches | 09758c99b1697be7697976c2032106a3904e58b0 | 8e308dd3fa0f6db5084d9971b83fe9bf95c49dac | optimalizovaný |

Clock A ec92f8b3fbe46ac409b51609d25d37febe3e4de6, B–E 63107bd03bb2cad838fa84f213cbd2a5d7f237f5. E produkční zdroj identický s HEAD kola 8. Před měřením instalována exact ordinal metoda a načten celý příslušný ranking modul; žádná změna fixture. 1040 hráčů, 25216 výsledků, 16 nul, 1029 rows, 3424 counted results, seed 1982, FAX W61; previous skutečně přepočten s rozšířenou historií mimo měřený úsek. Čas calculation + první output fingerprint bez replay scope, RSS whole-process high-water včetně přípravy. Kontrola canonical legacy hash, serializace a loader po timing/RSS. Bez instrumentace a bez nového tracemalloc (viz kolo 8).

| Varianta | Ranking wall ms | Output hash wall ms | Total wall ms | Total CPU ms | Peak RSS KiB |
|---|---:|---:|---:|---:|---:|
| A | 356.447 | 14.819 | 370.956 | 370.953 | 185488 |
| B | 262.602 | 14.823 | 277.375 | 277.352 | 185464 |
| C | 265.679 | 14.982 | 280.569 | 280.214 | 185468 |
| D | 366.786 | 16.821 | 385.270 | 384.594 | 159280 |
| E | 360.109 | 15.349 | 374.928 | 374.211 | 158312 |

Mediány po sloupcích; medián součtu nemusí být součet mediánů. B proti A −25.23 % wall (všech 5 B rychlejší než nejrychlejší A); C proti B +1.15 %, rozptyl se překrývá. D proti C +37.32 % wall, **všech 5 D pomalejší než nejpomalejší C**, současně RSS −26188 KiB (−25.57 MiB, −14.12 %). Toto je měřitelný kompromis konkrétního vstupního dávkování na history fixture, nikoli prokázaná mikroarchitektonická příčina (možné náklady opakované serializace/GC/alokací vyžadují profil). E proti D −2.68 % wall (překrývající se rozptyl), RSS −968 KiB. E proti A +1.07 % wall, RSS −27176 KiB (−26.54 MiB). Opakování podporuje smíšený výsledek kola 8 (původně +4.40 % wall), nikoli univerzální zrychlení. Dřívější samostatná výhra kola 5 se zde nepotvrdila, nelze ji používat jako obecnou predikci.

Raw (calculation wall s, output hash wall s, total CPU s, peak RSS KiB), pořadí podle bloku:
```text
A: (.356447,.014508,.370953,185492),(.360719,.017258,.377561,185452),(.323467,.014731,.338195,185496),(.363674,.020176,.383859,185488),(.327890,.014819,.342700,185480)
B: (.262602,.014773,.277352,185448),(.265321,.015950,.280884,185452),(.251783,.015055,.266162,185488),(.261617,.014194,.275818,185500),(.266280,.014823,.280911,185464)
C: (.268155,.014982,.283135,185468),(.247002,.014659,.261667,185400),(.265679,.014890,.280214,185404),(.264525,.014990,.279507,185492),(.287753,.015919,.303681,185496)
D: (.344693,.015400,.360081,159272),(.383411,.023614,.407026,159280),(.417267,.016821,.433615,159348),(.366786,.018484,.384594,159292),(.358446,.016449,.374888,159264)
E: (.376552,.014642,.390860,158312),(.356523,.015672,.372182,158328),(.373141,.016953,.390091,158324),(.333215,.015349,.348571,158264),(.360109,.014818,.374211,158276)
```
25/25 legacy canonical hash parity, JSON SHA-256, input/previous/output fingerprint parity (shodné i s history scénářem kola 8), 25/25 loader round-trip. Output fingerprint 6d825a777f1acd5a5f8110c4f8ccc5d3e16407160914f34e7477928256013906, previous 68ef53329a7a3a1eb1934512e603219ed5126b310f0f21998618a22b41553d1b, input 7001bdbfe466f38f038150e5b42e6a730db84a8136075fce82ccf2795314150d, JSON SHA-256 4d02ac3af9e0c9bcf4bbbe94eae325b70eefbbd15c1754fe0c3b07c97655a96c. 45/45 aktivních pytest v 0.21 s, očekávaný unchecked-list warning.

Reprodukce v checkoutu reportu:
```sh
A=be945627247998984b065050d9f473dd9bd172cd
B=9c07d6cdc408c8d88d0310493301c6a91892b674
C=9c20aff30ea9336e170f18db5ace6012a982aea1
D=8c743bf2ef7bccef0191b124cf71999f1a54a0df
E=09758c99b1697be7697976c2032106a3904e58b0
for order in 'A B C D E' 'B C D E A' 'C D E A B' 'D E A B C' 'E A B C D'; do
  for v in $order; do
    eval "ref=\${$v}"
    python scripts/benchmark_ranking_cumulative_experiment02.py --scenario history --ref "$ref"
  done
done
PYTHONPATH=src python -m pytest -q tests/domain/test_calendar_ranking_snapshot_hash_experiment02.py tests/domain/test_calendar_ranking_fingerprint_experiment02.py tests/domain/test_calendar_ranking_zeros_experiment02.py tests/domain/calendar/test_ordinal_experiment02.py
```
Lokálně --source ranking_baseline_full.py / ranking_round3_full.py / ranking_round5_full.py / ranking_round6_full.py, --clock-source baseline_full.py nebo src/beta_engine/domain/calendar/run_calendar.py; pytest -o markers=pr_critical.

### Rozhodnutí a další konkrétní krok

Ordinal zůstává nejsilnější rychlostní kandidát. Input batching zatím **neoznačovat za rychlostní optimalizaci**; v tomto testu výrazně šetří RSS za cenu CPU. Ponechat v izolovaném Draftu jako paměťovou variantu pro další měření, nikoli jako automatický produkční návrh. V dalším kole izolovaně profilovat skutečný input fingerprint na history fixture, porovnat full hash vs několik velikostí dávek (např. 128, 512, 2048) při totožném canonical hash a změřit CPU, RSS i traced peak, pak případného vítěze ověřit v celém ranking + output hash. Pokud žádná velikost nevyřeší kompromis, zachovat negativní výsledek a nepřidávat další kalibraci do produkce bez reálného workloadu. Native Tour/SQLite/Save/restart důkaz stále chybí.


## Kolo 10 — velikost dávek input hash a oddělení přípravy fixture

**Dávka 128 zachována; žádná nová produkční změna. DO NOT MERGE.** Ověření hypotézy z kola 9. Lokální zdrojový ranking blob 8e308dd3fa0f6db5084d9971b83fe9bf95c49dac a clock 63107bd03bb2cad838fa84f213cbd2a5d7f237f5; HEAD `8556409ae9cfbfda498569d71e8088afb8e0054e`. Nový benchmark `scripts/benchmark_ranking_batch_sizes_experiment02.py`. CPython 3.13.5, Pydantic 2.13.5, Linux x86_64, stejné omezení izolovaných importů jako předchozí kola. Tentokrát **všechny varianty připravují fixture i previous snapshot shodným nezměněným kódem kola 6** a teprve před měřením mění jedinou funkci input fingerprintu. To je jiná metodika než v kole 9, kde se načítala celá historická verze i pro přípravu. Záměrem je oddělit vliv odlišného stavu alokátoru a GC po přípravě; tato změna sama neprokazuje příčinu rozdílu mezi koly. Full (size 0) používá přesnou původní kanonickou hash expression z kola 3, 128/512/2048 vznikají změnou pouze dvou literálů velikosti dávky ve skutečném helperu. Bez persistentní změny kódu či formátu. Output batch hash, ordinal, zero index, validace i ostatní logika stejné. 

Fixture history z kola 8: seed 1982, 1040 hráčů, 25216 výsledků včetně dodatečných expirovaných, 16 nul, W61, skutečně přepočtený previous. Dvě samostatné cesty: samotný input hash již validních DTO (hash), nebo celý doménový ranking + první output fingerprint (ranking, včetně ověření previous i input/row validation). Příprava mimo časování. Fresh procesy, 4 opakování na variantu a cestu, vyvážené pořadí [0,128,2048,512], [128,512,0,2048], [512,2048,128,0], [2048,0,512,128]. 2 samostatné traced běhy na variantu a cestu (první pořadí a obrácené poslední), celkem 32 plain + 16 traced. Pilotní 2 běhy a 4 samostatné cProfile nejsou zahrnuty do mediánů. Peak RSS process high-water včetně identické přípravy; tracemalloc pouze měřený úsek. Čas a RSS z instrumentovaných běhů nelze srovnávat s plain. Canonical hash a případný loader kontrolovány po časování/RSS.

| Cesta | Dávka | Wall ms | CPU ms | Peak RSS KiB | Traced peak bytes |
|---|---:|---:|---:|---:|---:|
| Samotný hash | full | 305.291 | 305.198 | 173068 | 31735144 |
| Samotný hash | 128 | 129.914 | 129.649 | 143142 | 1719232 |
| Samotný hash | 512 | 133.495 | 133.500 | 143242 | 1719232 |
| Samotný hash | 2048 | 245.188 | 245.185 | 144820 | 3480834 |
| Ranking + output hash | full | 386.190 | 386.131 | 187896 | 42168868 |
| Ranking + output hash | 128 | 375.955 | 373.538 | 158108 | 12404916 |
| Ranking + output hash | 512 | 374.836 | 374.814 | 158058 | 12404938 |
| Ranking + output hash | 2048 | 364.726 | 364.123 | 159922 | 13900926 |

Samotný hash 128 proti full −57.45 % wall, −94.58 % traced peak; 512 srovnatelné, 2048 pomalejší a větší peak. V celém rankingu je medián 128 proti full −2.65 % wall, RSS −29788 KiB (−29.09 MiB, −15.85 %) a traced peak −70.58 %. Jednotlivé plain časy se překrývají, neoznačovat za robustní časový přínos. 2048 má nejnižší ranking medián (−5.56 % proti full), ale slabší isolated hash a vyšší RSS/traced peak proti 128. Žádný dostatečný důkaz pro změnu 128 na 512/2048 ani hybrid. Tento výsledek nevyvrací regresi D vs C z kola 9 s jinak připravenou fixture.

Samostatný CPU cProfile input hashe: 0/128/512/2048 celkem 0.326/0.180/0.181/0.295 s; všech 26272 volání model_dump, jejich cumulative CPU 0.204/0.077/0.079/0.186 s, vlastní to_python CPU 0.064/0.058/0.059/0.061 s. json.dumps 1/208/55/16 volání, cumulative 0.062/0.051/0.050/0.052 s. Profil tedy ukazuje hlavní rozdíl mimo samotný Pydantic core serializer a mimo JSON encoding, v Python overhead kolem model_dump; jeho příčinou může být např. GC při hromadění slovníků, ale tento experiment GC přímo neměřil. Profilované časy nejsou plain benchmark.

Raw plain (wall s, CPU s, peak RSS KiB):
```text
hash full: (0.346851,0.346855,173064),(0.312810,0.312621,173076),(0.297772,0.297775,173072),(0.288735,0.288742,173040)
hash 128: (0.132452,0.132459,143036),(0.130744,0.130207,143036),(0.125342,0.125340,143248),(0.129085,0.129091,143368)
hash 512: (0.139336,0.139341,143240),(0.127653,0.127659,142988),(0.140417,0.140423,143244),(0.123550,0.123557,143368)
hash 2048: (0.250453,0.250450,144812),(0.228463,0.228467,144828),(0.239924,0.239920,144808),(0.265650,0.264019,144916)
ranking full: (0.385027,0.384954,187880),(0.403355,0.403272,187880),(0.387353,0.387308,187912),(0.379409,0.379410,187932)
ranking 128: (0.364649,0.364649,158148),(0.390359,0.389927,158016),(0.355905,0.355906,158096),(0.387261,0.382426,158120)
ranking 512: (0.361054,0.361054,158064),(0.405141,0.402357,158052),(0.386799,0.386753,158116),(0.362872,0.362875,158028)
ranking 2048: (0.366177,0.365356,159896),(0.379638,0.379532,159948),(0.363275,0.362890,159828),(0.350946,0.350888,160072)
```
Raw traced (wall s, CPU s, RSS KiB, traced peak bytes):
```text
hash full: (1.073540,1.073515,188204,31735144),(1.123190,1.120662,188244,31735144)
hash 128: (.883911,.883861,144104,1719232),(.877425,.876533,143704,1719232)
hash 512: (.907227,.906857,143972,1719232),(.868057,.868005,143960,1719232)
hash 2048: (1.027541,1.025902,146504,3480834),(1.016994,1.015978,146260,3480834)
ranking full: (1.683910,1.683853,206312,42168891),(1.691835,1.691573,206356,42168845)
ranking 128: (1.485171,1.484501,163464,12404916),(1.520576,1.520517,163516,12404916)
ranking 512: (1.602402,1.601653,163424,12404960),(1.542960,1.542136,163424,12404916)
ranking 2048: (1.567939,1.567331,165024,13900949),(1.535646,1.535041,165004,13900903)
```
48/48 měřených canonical input hash kontrol; 24/24 kompletní ranking JSON a output hash parity, 24/24 loader round-trip. Input 7001bdbfe466f38f038150e5b42e6a730db84a8136075fce82ccf2795314150d; ranking output 6d825a777f1acd5a5f8110c4f8ccc5d3e16407160914f34e7477928256013906, JSON 4d02ac3af9e0c9bcf4bbbe94eae325b70eefbbd15c1754fe0c3b07c97655a96c, shodné s koly 8/9. 45/45 aktivních pytest v 0.23 s, očekávaný unchecked-list warning.

Reprodukce v checkoutu reportu (helper 128 zůstává beze změny):
```sh
for mode in hash ranking; do
  for order in '0 128 2048 512' '128 512 0 2048' '512 2048 128 0' '2048 0 512 128'; do
    for size in $order; do
      python scripts/benchmark_ranking_batch_sizes_experiment02.py --mode "$mode" --size "$size"
    done
  done
  for order in '0 128 2048 512' '128 512 0 2048'; do
    for size in $order; do
      python scripts/benchmark_ranking_batch_sizes_experiment02.py --mode "$mode" --size "$size" --memory
    done
  done
done
for size in 0 128 512 2048; do
  python scripts/benchmark_ranking_batch_sizes_experiment02.py --mode hash --size "$size" --profile
done
PYTHONPATH=src python -m pytest -q tests/domain/test_calendar_ranking_snapshot_hash_experiment02.py tests/domain/test_calendar_ranking_fingerprint_experiment02.py tests/domain/test_calendar_ranking_zeros_experiment02.py tests/domain/calendar/test_ordinal_experiment02.py
```
Lokální pytest s -o markers=pr_critical. 

Další konkrétní krok: diagnostika cyclic GC, nikoli vypnutí validace nebo automatické vypnutí GC. Přidat samostatný diagnostický GC callback (generation, counts, CPU time; bez tracemalloc při běžném timing), stejný fixture, stejná příprava a také cross-variant příprava jako v kole 9; ověřit, zda odlišný stav collector/allocator vysvětluje paradox. Pokud ne, zaznamenat neobjasněný efekt a přejít k nezávislé hypotéze. Žádné vypnutí GC v produkci bez důkazu životnosti objektů a native service testů. Kompletní native Tour/SQLite/Save/restart důkaz stále chybí.
