# Gen II‑L5 · lokální validace rankingu a kompaktní přenos

**EXPERIMENT — DO NOT MERGE**

**D má smysl ověřit v dlouhém běhu.** Ve třech týdnech zkrátila čas včetně Save a přechodů ze 125,331 s na 90,567 s. Proti A ušetřila **27,74 %**, proti rychlejší samostatné variantě C **11,34 %**. I po započtení otevření a tří restartů ušetřila 25,76 % proti A a 10,17 % proti C. Na pozdním hustém slotu se Save byly úspory 60,30 % a 40,09 %, s otevřením a restartem 30,22 % a 15,88 %.

Doporučuji další experiment A/C/D ze stejného W52 vstupu přes Season Transition do S1W6. Zvlášť sledovat reopen, růst RSS rodiče a cenu přechodů. Dvě opakování na variantu a jediný stroj nestačí k odhadu rozptylu dlouhé sezony. První série měla u tří týdnů proti C menší přínos (5,20 %). Podíl úspory závisí na zatížení a velikosti rankingu. Produkční kontrakt a rozhodnutí o merge zůstávají na Radimovi.

## Průměry dvou opakování

Časy v sekundách. „Celkem“ zahrnuje i otevření a restarty. CPU je čas rodiče během hry včetně Save, poslední dvě čísla jsou oddělené paměťové špičky v MiB včetně reopen rodiče. Přenosy jsou přesné počty bajtů.

| Scénář | Hra + Save | Celkem | CPU | Sloty | Save | Přechody | Reopen | Vstup | Oba směry | Rodič | Workeři |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 3 týdny A | 125,331 | 135,303 | 93,736 | 100,183 | 5,514 | 4,700 | 7,525 | 222804216 | 489335932 | 1236,0 | 716,5 |
| 3 týdny B | 114,559 | 124,632 | 83,360 | 89,710 | 5,210 | 4,874 | 7,421 | 222804216 | 489335932 | 1113,9 | 720,0 |
| 3 týdny C | 102,154 | 111,820 | 92,048 | 77,672 | 5,336 | 4,704 | 7,161 | 75535956 | 342067672 | 1231,1 | 483,5 |
| 3 týdny D | 90,567 | 100,452 | 80,699 | 66,095 | 5,156 | 4,766 | 7,432 | 75535956 | 342067672 | 1103,6 | 493,5 |
| S1W6 A | 45,485 | 78,712 | 27,215 | 44,193 | 1,007 | — | 23,505 | 112859960 | 158256734 | 2264,5 | 1780,5 |
| S1W6 B | 33,361 | 67,535 | 15,485 | 31,863 | 1,197 | — | 24,544 | 112859960 | 158256734 | 1981,8 | 1781,0 |
| S1W6 C | 30,141 | 65,294 | 27,829 | 28,931 | 0,924 | — | 25,811 | 8945652 | 54342426 | 2186,8 | 457,5 |
| S1W6 D | 18,056 | 54,924 | 15,859 | 16,790 | 0,970 | — | 27,471 | 8945652 | 54342426 | 1876,1 | 453,5 |

**Kde se čas ušetřil.** U tří týdnů D proti A ušetřila 34,764 s, z toho 34,088 s připadá na sloty. C sama snížila vstup o 66,10 % a celkový přenos o 30,10 %. D proti C zachovala přesně stejný přenos a snížila CPU rodiče o 12,33 % a jeho špičku RSS o 10,36 %. U pozdního slotu klesl proti A vstup o 92,07 %, součet špiček workerů o 74,53 % a špička rodiče o 17,15 %. Výsledky zpět do rodiče mají ve všech režimech 266 531 716 B za tři týdny a 45 396 774 B u pozdního slotu.

**Regrese.** U tří týdnů měla D proti C o 10 MiB vyšší součet špiček workerů (+2,07 %), o 0,271 s delší reopen a o 0,062 s delší přechody. Proti A trvaly přechody o 1,40 % déle. U pozdního slotu D prodloužila samotný reopen proti A o 3,966 s (+16,87 %) a proti C o 1,660 s (+6,43 %). Save v D byl o 4,97 % pomalejší než v C. Nejnižší CPU rodiče na pozdním slotu měla B, D potřebovala o 2,42 % více. U krátkého scénáře jde primárně o kontrolu správnosti. Malé rozdíly v těchto vzorcích nelze spolehlivě připsat změně algoritmu.

## Shoda a hranice ověření

Žádná sportovní neshoda. V každém ze 8 běhů scénáře weeks hrálo 16 Edic po osmi účastnících týdně z populace 1 040 hráčů. Každý běh prošel 252 příkazů, 156 Save, 9 slotů a 336 zápasů. Všech osm pozdních běhů prošlo 64 zápasů z jednoho slotu, Save a restart. Ve všech úplných pokusech byl počet restartů poolu i náhradních výpočtů v rodiči nulový. Proti [K‑27 2B](../experiment_gen2_k27/bench1040.jsonl.gz) souhlasí počáteční stav i všechny tři týdenní hlavy včetně kořenů. Proti [starému proof A](../experiment_gen2_slot_ranking/proof-A.jsonl) souhlasí pozdní plný vstup, počáteční a konečná hlava. Lokálně byl navíc ověřen archiv původních odpovědí workerů (49 784 389 B, SHA‑256 `1120ad2338af199b54b09b24eca70e1421ddde27a6e238b90ead927d3c160c72`) a poté SHA‑256 každého z 64 celých textů výsledků podle ID. Archiv lze obnovit pomocí původního proof A.

| Konec | Revize | Kořen ledgeru | Produkční checkpoint |
|---|---|---|---|
| S0W14 | g2-drive-000424 | `4dd1e3fa9590092063454a06cb6c6a5880cc4fa04a0ca0d3c10e8d6528eb384a` | `029604476815ccb9e14496c63e5828d125583e3db9d283fd24f56d8677f03ff7` |
| S1W6 po slotu | g2-drive-002627 | `9c91112cbe5d2a2f22aca9c30ef26ffed72ba270db96d034712711aa0284f029` | `f867515482a6188e20df741ed07a60f7643d5c7523e04616fe0b579ccd5fcc4a` |

[Test souběhu](../../../tests/experiment_gen2/test_g2_slot_isolation.py) připravuje nezávislé Saved Runy red a blue se semeny 802 a 803 přes HTTP/SQLite. Srovnává jednotlivé kontroly s dvojicemi vypnuto/zapnuto, zapnuto/vypnuto a zapnuto/zapnuto. Kontroluje odlišný ranking, metody tříd během validace, chybu v druhé Edici a další platnou dekódovací operaci, stale Preview, retry a restart. [Test částečného slotu](../../../tests/experiment_gen2/test_g2_k27.py) zkouší mutaci vráceného kalendáře, poškozené hodnoty i schéma, neznámou strukturu validátoru a návrat po chybě před commitem Save. [Test compact](../../../tests/experiment_gen2/test_g2_compact_slot_worker.py) porovnává přímo bajty skutečných výsledků s výpočtem v rodiči.

```bash
GITHUB_EVENT_NAME=gen2_l5_acceptance python -m pytest tests/experiment_gen2 --durations=8 --tb=short
GITHUB_EVENT_NAME=gen2_l5_acceptance python -m pytest tests/api/test_calendar_global_slots.py -k 'real_overlapping_slots_save_restart_and_points or retry_concurrent_stale_rollback_and_rehashed_slot or restore_partial_slot_retains_accepted_result_and_exact_retry' --tb=short --durations=5
```

Stav kontrol a odkazy na běhy posledního SHA jsou v [draftu #2096](https://github.com/Jasmetk0/squash-tour-beta/pull/2096). Přeskočené kontroly se nezapočítávají jako úspěšné. Rozsah je interní experiment bez změn datových balíčků, distribuce nebo schválení vydání.

## Co přesně se změnilo

[Zadání Worku](https://github.com/Jasmetk0/squash-tour-beta/pull/2092#issuecomment-7648848618) navazuje na #2092 na `649b5a5dc832d7bb156d0e0ba7e02f4501d15598`. V době přípravy ověřen `buuk` na `674e17efc7ad745eba161169dca327fdcbaa6633` (#2078), AGENTS.md, Master §§31.41 a 36 a pravidla pre-alpha testů. K‑27 z #2088 je ve všech buňkách zapnutý. Kompaktní přenos pochází z #2046 na `571052e6c47efee0bdee6cb786110e8521c068d2`. [Dřívější pilot Worku](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48948538185/job/150550019399) na `9dacd918bdfb94b08ff2a1bec8420826056675a0` poskytl vzor rozsahu. Zde se používají vlastní lokální běhy a existující SQLite z #2088 a #2092.

| Varianta | G2_PARALLEL_INPUT | G2_SLOT_RANKING |
| --- | --- | --- |
| A | full | 0 |
| B | full | 1 |
| C | compact | 0 |
| D | compact | 1 |

- [SlotDecoder](../../../src/beta_engine/experiment_gen2/slot_ranking.py) se vytvoří pro jeden Preview nebo Execute. Execute znovu připravuje a ověřuje vstupy. Jeho Apply a validace změněných Edic používají tentýž lokální dekodér. Mezi příkazy zůstává jen kompilované schéma. Shodu klíče určují serializované bajty, vrácený objekt musí navíc přesně obnovit celý text. Každý snapshot má vlastní měnitelný `run_calendar`. Neznámé schéma, chyba validace nebo rozdíl textu vrací rozhodnutí původnímu validátoru.
- Globální přepisy metod Pydantic zmizely i z obecného Preview v Gen II. Volitelný interní parametr předává funkci pro kontrolu plánu na přesném místě původní validace. Zmizel nosič textu a kontrola zásobníku. Kontrola odlišného typu a výchozí cesta dál používají původní round trip. Produkční volající nezadávají privátní parametry.
- [SlotPool](../../../src/beta_engine/experiment_gen2/parallel_slots.py) je svázaný s konkrétním úložištěm ovladače. Výsledky přebírá `accept_slot` explicitně. Žádné globální nahrazení `accept_slot` ani `calculate_match`. Výchozí režim je dál full bez sdílení rankingu. Bez změny sportovních pravidel, formátu Saved v2, ledgeru, výchozího počtu workerů nebo algoritmů otisku.
- Hranicí je experimentální L5. Zděděné adaptéry projekcí, historie, otisků a zápisů v L2/L5 stále dočasně přepínají jiné symboly modulů. Reentrantní zámek serializuje jejich rozsahy mezi L5 Runy ve stejném procesu. Měření ani test neslibují škálování na paralelní Runy nebo izolaci od souběžného produkčního HTTP serveru. Samotné dekodéry se mohou překrývat. Zámek se netýká vzájemného výpočtu čtyř workerů.

## Původ dat a reprodukce

Měřený commit všech čtyř variant je `8ffc74717d9ef7533d3d45313e1db08b192e55f7`. SHA-256 [ovladače](../../../scripts/experiment_gen2_slot_matrix.py) je `34f0bfa1b67671fda86dfcbdde1c7d239dfaba9fa684d898a640697eea0955d2`. Linux x86_64, AMD EPYC 9V45, kvóta 4 CPU a 16 GiB RAM. CPython 3.11.16, SQLite 3.53.1, pydantic 2.13.5, pydantic-core 2.46.5 a SQLAlchemy 2.1.4. V každém procesu `PYTHONHASHSEED=0`, `G2_L5=1 G2_K27=1 G2_SHARE=1 G2_INCR=1 G2_PARALLEL=4 G2_PARALLEL_TRANSFER=json`, seed příkazů 231, semena připravených Edic jsou součástí SQLite. Nové Edice vytváří stejný [sezonní ovladač](../../../scripts/experiment_gen2_season.py) se seedem `1000 + 10 * week + index`.

| Scénář | Soubor, počáteční revize | Bajtů | SHA-256 SQLite |
| --- | --- | ---: | --- |
| short | small/test.l5, g2-drive-000023 | 1 167 360 | `eb52a61c3c026fb89b51ca0fdf4bd3bc8c9efaffa0c29d09bffd545cd7862065` |
| weeks | p1040/base.l5, g2-drive-000268 | 60 538 880 | `c4939b8538841f65e53650adfea32e67e45b9c390c8f01ea737be709589c7c73` |
| late | slot-ready.l5, g2-drive-002626 | 1 615 810 560 | `91d56ec6813b292da949c08152e0cc44b50d5ad981765309d66dff659d7cecb3` |

Příprava prvních dvou souborů je v [receptu K‑27](../experiment_gen2_k27/README.md), malá kopie po dvou týdnech z W4 a společný vstup W52 pro 1 040 hráčů. Pro [pozdní kopii](../experiment_gen2_slot_ranking/README.md) použijte týž 2B po 47 přechodech včetně Season Transition a přípravu 16 Edic v S1W6. Zde se měří první hustý slot této kopie. Samotné měřené tři týdny S0W11–13 obsahují tři Week Transition. Vstupní SQLite nejsou v Gitu. Nově sestavená databáze může mít jiné fyzické bajty. Před novou řadou zaznamenejte jejich skutečnou identitu a sdílejte jednu uzavřenou předlohu pro všechny varianty.

V čistém pracovním stromu měřeného SHA s aktivním Python prostředím umístěte vstupy pod uvedenými názvy do nadřazeného adresáře. Výstupní adresáře musejí být nové.

```bash
set -e
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/src:$PWD/scripts:$PWD"
m=scripts/experiment_gen2_slot_matrix.py
python "$m" short ../small/test.l5 --out ../matrix-short > ../matrix-short.log 2>&1
python "$m" weeks ../p1040/base.l5 --out ../matrix-weeks > ../matrix-weeks.log 2>&1
python "$m" late ../slot-ready.l5 --out ../matrix-late > ../matrix-late.log 2>&1
python docs/diagnostics/experiment_gen2_slot_matrix/resume.py ../p1040/base.l5 --reference ../matrix-weeks/4D.jsonl > ../matrix-resume.jsonl 2> ../matrix-resume.err
```

Každý pokus má čerstvý proces, vlastní kopii SQLite bez WAL a nový pool. Jednotlivé pokusy běží sériově. Krátká kontrola A/B/C/D zahrnuje 32 hráčů, dvě Edice po čtyřech, dva týdny, 4 sloty a 12 zápasů. Obě velké řady běží A/B/C/D a D/C/B/A. Začínají kontrolou SHA souboru v každém procesu. Konec řady znovu kontroluje původní soubor. Druhé průchody nepřepisují první.

## Jak číst důkazy

- [Krátké vzorky](short.jsonl.gz), [tři týdny](weeks.jsonl.gz), [pozdní slot](late.jsonl.gz) a [pokračování v novém procesu](resume.jsonl.gz) jsou plné výstupy JSONL spojené v pořadí měření. Soubory `*.log.jsonl` obsahují UTC starty a stav každého pokusu. [Kontrola](report.py) běží na finálním stromu příkazem `python docs/diagnostics/experiment_gen2_slot_matrix/report.py` bez enginu a bez databáze.
- `part.proof` zaznamenává po každém příkazu akci, ID, produkční otisk checkpointu a Tour. Pro každý Save obsahuje revizi, kořen ledgeru a oba otisky. Slot obsahuje otisk snapshotu, SHA-256 efektivního vstupu, rozdělení ID a pro každý zápas v pořadí úplného rozpisu ID a SHA-256 celého JSON výsledku přímo z workeru. Před přijetím proběhne standardní validace výsledků. Po přijetí se zkontroluje řazení, snapshot a počet Edic. Při prvním rozdílu ovladač odmítne další pokus.
- Efektivní projekce zahrnuje Run, větev, týden, otisk snapshotu a zdrojového zdraví, všechny hráče a naplánované zápasy v pořadí. Ověřuje se její zpětné načtení, přesná shoda s přenášeným compact JSON a totožnost projekce napříč variantami. Full převádí celý zmrazený slot. Přenášený text je shodný v rámci režimu. Čítač vstupu počítá délku UTF‑8 krát počet odeslaných dávek. Celkový přenos přičítá JSON výsledků. Režie IPC, obálka a seznamy ID nejsou započtené.
- `wall` je součet průchodů přes skutečný týden nebo pozdní slot včetně Save. Zahrnuje start workerů, kontrolní otisky a pozorování výsledků. Čas `slots` a `transition` zahrnuje Preview a Execute, Save má zvláštní čas. Do `inclusive_wall` navíc vstupuje první otevření, zavření, všechny restarty databáze, kontroly a ukončení poolu. Importy Pythonu, kopie a počáteční kontrola souboru jsou mimo obě veličiny. CPU je procesní čas rodiče. `complete.hwm_kib` je vrchol RSS rodiče včetně reopen, pro tabulky převedený na MiB. `worker_hwm_mb` je největší zaznamenaný součet VmHWM živých workerů v MiB. Vrcholy nemusely nastat současně.
- Po každé části se uzavře runtime i spojení SQLite. Nová instance se sémantickou kontrolou musí vrátit shodný stav bez obnovy rozpracovaného příkazu a se správným číslováním. Pool mezi týdny zůstává. Doplňkový [resume.py](resume.py) spouští pro každý ze tří týdnů D nový interpret i čtyři nové workery nad pokračující kopií. Porovnává celou stopu a přenos s 4D. Jeho časy jsou mimo průměry.

## Vývojové pokusy

První krátký pokus na `d59f37f58d4295fa2a068d074fcd54d306b89887` zastínil metodu transition časovým čítačem. [Vstup](failed-short.jsonl) a [chyba](failed-short.txt) dokládají přerušení před dokončením prvního týdne. Oprava v `dbde3c484c57979239aa2263631f9a2ca0f22977` oddělila název čítače. Na tomto SHA proběhly samostatné řady [short](pilot-short.jsonl.gz), [weeks](pilot-weeks.jsonl.gz) a [late](pilot-late.jsonl.gz). Během auditu se objevil další globální přepis metod GlobalTourState ve starší validaci mimo slot. Odstraněn v `cf9473e562010faa35bdf884beb57fe87fe63cea`. Obě sady jsou uchovány odděleně. Kontrolní skript porovnává kompletní stopy i přenosy mezi oběma SHA. První série nevstupuje do výsledných průměrů.
