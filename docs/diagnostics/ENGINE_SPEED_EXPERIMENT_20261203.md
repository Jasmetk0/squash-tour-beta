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
