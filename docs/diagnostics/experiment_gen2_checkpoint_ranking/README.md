# Gen II‑L5 · Opakované otisky při přísném čtení checkpointu

**EXPERIMENT — DO NOT MERGE** · [Draft #2119](https://github.com/Jasmetk0/squash-tour-beta/pull/2119) nad [#2114](https://github.com/Jasmetk0/squash-tour-beta/pull/2114) · [Profil validace](PROFILE.md) · [Všechna měření](RUNS.md) · [Přepočet archivu](report.py)

**H zkrátilo restart nad rámec G v 15 z 16 párů.** Na S1W6 ušetřilo v průměru 1,488 s, na S0W11 0,362 s. Ve všech osmi blocích byl průměrný restart s H kratší. Na S1W6 se přínos projevil i ve většině celých průchodů. Na S0W11 zkrátilo H průchod jen o 0,188 s a výsledky jednotlivých párů se lišily. Špička RSS se prakticky nezměnila.

**Doporučuji ponechat H** jako samostatnou volbu pro ověřování restartu s větším rankingem. Ze dvou uložených stavů nelze vyvozovat zrychlení běžného slotu, menší paměťovou náročnost ani úsporu za celou sezonu. Pro případné další posouzení má největší smysl sledovat počet průchodů živým grafem při plném GC a cenu převodu modelů při validaci. Zachovávám pravidla pro GC i všechny sportovní kontroly.

## Čistá série na 1 040 hráčích a 16 Edicích

Čtyři samostatné bloky G/H/H/G v každém scénáři, oba přepínače na stejném SHA `128aacf960fcc96067955f8a480e23cad0b228aa`. Všech 32 měřených a šest přípravných pokusů včetně malého S0W6 se shoduje s původním G z #2114. V sérii nedošlo k žádné neshodě ani selhání. Z výpočtu jsem nevyřadil žádný měřený pokus.

| Čas v sekundách | G | H | Změna průměru | Medián párové změny | H rychlejší |
|---|---:|---:|---:|---:|---:|
| S1W6 · Restart | 22,788 | 21,301 | −6,53 % | −6,13 % | 8/8 |
| S1W6 · Průchod | 51,122 | 49,657 | −2,87 % | −3,46 % | 7/8 |
| S1W6 · Další slot | 10,690 | 11,088 | +3,72 % | −1,56 % | 5/8 |
| S1W6 · Včetně dalšího slotu a Save | 62,323 | 61,267 | −1,69 % | −2,77 % | 6/8 |
| S0W11 · Restart | 14,264 | 13,901 | −2,54 % | −3,16 % | 7/8 |
| S0W11 · Průchod | 34,221 | 34,033 | −0,55 % | −0,16 % | 5/8 |
| S0W11 · Další slot | 6,036 | 5,936 | −1,66 % | −1,95 % | 6/8 |
| S0W11 · Včetně dalšího slotu a Save | 40,464 | 40,178 | −0,71 % | −0,83 % | 5/8 |

![Osm párových změn pro každé měření. Přínos restartu je zřetelnější v S1W6.](pairs.svg)

| Rodičovské procesy | G CPU s | H CPU s | Změna | G peak RSS MiB | H peak RSS MiB | Změna |
|---|---:|---:|---:|---:|---:|---:|
| S1W6 · Restart | 22,757 | 21,268 | −6,54 % | 1449,7 | 1450,2 | +0,03 % |
| S1W6 · Průchod | 46,771 | 45,295 | −3,15 % | 1449,7 | 1450,2 | +0,03 % |
| S1W6 · Další slot | 9,344 | 9,587 | +2,60 % | 1516,1 | 1512,6 | −0,23 % |
| S1W6 · Včetně dalšího slotu a Save | 56,625 | 55,404 | −2,16 % | 1516,1 | 1512,6 | −0,23 % |
| S0W11 · Restart | 14,232 | 13,870 | −2,54 % | 1160,2 | 1161,8 | +0,13 % |
| S0W11 · Průchod | 29,919 | 29,748 | −0,57 % | 1160,2 | 1161,8 | +0,13 % |
| S0W11 · Další slot | 4,932 | 4,851 | −1,65 % | 1166,4 | 1168,3 | +0,16 % |
| S0W11 · Včetně dalšího slotu a Save | 35,058 | 34,809 | −0,71 % | 1166,4 | 1168,3 | +0,16 % |

- **S1W6** po 64 zápasech. Restart se zkrátil ve všech párech a spotřeba CPU klesla ve stejné míře. Z 0,398 s průměrného prodloužení dalšího slotu o 32 zápasech připadá 0,304 s na `SlotPool.compute`, včetně komunikace a dekódování odpovědí v rodiči. Ve třech párech na začátku série byl tento interval s H delší o 21 až 43 %. V dalších pěti párech byl celý další slot kratší. Na výsledku se proto výrazně podepisuje první blok.
- **S0W11** po 32 zápasech. Část úspory na restartu se v celkovém čase ztrácí při prvním otevření před slotem, které trvalo 10,682 s v H a 10,468 s v G. Počítáno od konce prvního Open vychází průchod o 1,70 % kratší. Plný průchod počítá všechna otevření. Nejpomalejší relativní restart H v páru 4b byl o 4,59 % delší než odpovídající G. Další slot o 16 zápasech byl rychlejší v šesti párech.
- **Co ubylo** v [samostatném profilu](PROFILE.md). Každý snapshot se v G převáděl na data pro otisk třikrát, každá vazba čtyřikrát. V H je to jednou na objekt. Výpočty snapshotů klesly z 48 na 16 a z 96 na 32. U vazeb ze 64 na 16 a ze 128 na 32. Počty žádostí o otisk i provedených doménových kontrol jsou zachované. Bez času GC trvaly tyto výpočty včetně serializace 1,906 → 0,704 s v S1W6 a 0,367 → 0,167 s v S0W11. Další náklady zahrnují úplné sběry GC, konstrukci modelů a jednotlivé ověřování rally, časové osy a staminy.

### Jak moc záleží na jednotlivých blocích

Procenta vždy srovnávají průměr H s průměrem G. První čtyři sloupce ukazují jednotlivé bloky, každý s dvojicí G a dvojicí H. Vpravo je rozpětí změn ze čtyř přepočtů, kdy se vynechá postupně jeden celý blok. Jde o kontrolu citlivosti. Celkový výsledek zahrnuje všechny pokusy a rozpětí nepředstavuje statistický interval spolehlivosti.

| Čas | Blok 1 | Blok 2 | Blok 3 | Blok 4 | Při vynechání jednoho bloku |
|---|---:|---:|---:|---:|---:|
| S1W6 · Restart | −4,51 % | −9,00 % | −7,61 % | −4,99 % | −7,21 až −5,71 % |
| S1W6 · Průchod | −0,03 % | −4,61 % | −3,13 % | −3,71 % | −3,82 až −2,29 % |
| S1W6 · Další slot | +18,55 % | +2,79 % | −2,18 % | −4,41 % | −1,32 až +6,50 % |
| S1W6 · Včetně dalšího slotu a Save | +3,26 % | −3,34 % | −2,91 % | −3,83 % | −3,36 až −0,98 % |
| S0W11 · Restart | −3,74 % | −4,15 % | −1,56 % | −0,63 % | −3,17 až −2,00 % |
| S0W11 · Průchod | +0,97 % | −1,93 % | −0,36 % | −0,91 % | −1,07 až −0,09 % |
| S0W11 · Další slot | +3,46 % | −1,89 % | −6,14 % | −1,95 % | −3,36 až −0,11 % |
| S0W11 · Včetně dalšího slotu a Save | +1,35 % | −1,90 % | −1,26 % | −1,06 % | −1,41 až −0,31 % |

## Samostatná kontrola pokračování

V hlavní sérii měla první tři srovnání v S1W6 výrazně delší další slot s H. Abych ověřil, zda se dřívější úspora vrací v podobě dodatečného sběru paměti, použil jsem [další dva bloky G/H/H/G](continuation.py) na scénář. V každém z 16 případů se nejprve ověřila a zkopírovala stejná uložená databáze po prvním Save z #2114. V novém procesu se otevřela, odehrál se další slot a následoval Save. Opět se ověřily přepínače, stavy a po ukončení měřených intervalů i otisky všech přijatých zápasů a obou událostí proti G. Všechny pokusy prošly.

Pozorovatel měří délky všech pauz GC v rodiči. Při úplném sběru navíc zapíše místo podle zásobníku. Spadá sem i explicitní sběr při zmrazení haldy v L5. Sběr v kategorii `pool` proběhl ve volání `SlotPool.compute` v rodičovském procesu. Celkové časy a vnořené úseky se nesčítají. Po odečtení GC zůstává i režie pozorovatele a čekání na workery. Oproti hlavní sérii je odlišný vstupní skript a okamžik některých importů. Tato doplňková měření uvádím samostatně.

| Průměry v sekundách kromě RSS | S1W6 G | S1W6 H | S0W11 G | S0W11 H |
|---|---:|---:|---:|---:|
| Otevření | 23,921 | 21,906 | 14,692 | 13,825 |
| Během otevření GC všech generací | 12,357 | 11,889 | 7,872 | 7,718 |
| Otevření mimo GC | 11,563 | 10,017 | 6,819 | 6,107 |
| GC 2 uvnitř `_decode_cp` při otevření | 6,226 | 4,708 | 5,496 | 5,442 |
| Další slot | 11,118 | 11,060 | 6,245 | 6,077 |
| Během slotu GC všech generací | 3,317 | 3,370 | 1,592 | 1,473 |
| Další slot mimo GC | 7,801 | 7,690 | 4,653 | 4,604 |
| Během slotu SlotPool.compute | 3,224 | 3,098 | 2,057 | 2,043 |
| V poolu generace 2 rodiče | 0,639 | 0,645 | 0,232 | 0,241 |
| CPU rodiče během slotu | 9,629 | 9,603 | 5,067 | 4,977 |
| Špička RSS po slotu (MiB) | 1524,2 | 1525,5 | 1167,1 | 1168,7 |
| Další Save | 0,514 | 0,499 | 0,213 | 0,207 |

- **[S1W6](late-continuation.jsonl)** má v G při každém otevření 18 úplných sběrů v `_decode_cp`, jeden v `_freeze_heap` a osm jinde. V H je to vždy 15, jeden a devět. Úplné sběry v dekodéru zrychlily o 1,518 s. Za celé otevření se na všech generacích GC ušetřilo 0,468 s. Také doba otevření mimo GC klesla ve všech čtyřech párech.
- **[S0W11](semi-continuation.jsonl)** má pro oba přepínače stejných 11 úplných sběrů uvnitř dekodéru, jeden při zmrazení a devět jinde. H zkrátilo dobu otevření po odečtení pauz ve všech čtyřech párech. Čas úplných sběrů uvnitř dekodéru se snížil jen ve dvou.
- **Další slot** v S1W6 trval v průměru o 0,057 s kratší dobu při zapnutém H. Během výpočtu v poolu bylo vždy pět úplných sběrů rodiče, v S0W11 tři. V žádném z 16 dalších slotů neměl úplný sběr na zásobníku `_decode_cp`. V S1W6 se neopakovalo průměrné zpomalení z hlavní série. Bez této diagnostiky v původních pokusech nelze jejich výkyvy zpětně přesně připsat GC nebo workerům. Nezjistil jsem systematický přesun nákladu z otevření do následujícího slotu.

## Co přesně dělá H

[Změna v L5](../../../src/beta_engine/experiment_gen2/runtime_l5.py) přidává volbu `G2_CP_RANKING=1`. Funguje jen spolu s G (`G2_CP_TAGGED=1`). Bez G se H ignoruje. Bez nového příznaku zůstává původní zvolená cesta. Návrat k G je možný bez konverze úložiště.

[Lokální tabulka otisků](../../../src/beta_engine/experiment_gen2/checkpoint_ranking.py) využívá stávající [kontext pro čisté výpočty](../../../src/beta_engine/domain/replay_scope.py). Po dobu jednoho volání `adapter.validate_json(text)` nastaví soukromou hodnotu `ContextVar`. Uloží pouze řetězec vrácený výpočtem `fingerprint` pro přesný typ `CalendarOfficialRankingSnapshot` nebo `TournamentRankingSnapshotAuthority`. Výpočet poprvé proběhne v původním doménovém kódu. Klíčem je identita konkrétního živého objektu a jméno hodnoty. Tabulka uchovává i referenci a před opětovným použitím se kontroluje `is`.

- Nejvýše 64 záznamů na jednu událost. Při naplnění se každý další nový otisk prostě spočítá. Na sledované Edice je třeba 32 záznamů v jednom slotu. Druhý slot vždy začíná s prázdnou tabulkou.
- Nezapisuje se žádný důkaz, že už prošel validátor, ani složené hodnoty nebo historie. Vnější kontext přehrávání se nikdy nepoužije jako zdroj otisků. Token se v `finally` vrátí a soukromá tabulka se vyprázdní i po výjimce. Žádné nové globální přepisování funkcí, sdílená cache ani změna GC.
- Pydantic vytváří objekty z interního JSON. Do skončení validace je nikdo z volajících nedostane. Při revizi jsem kontroloval přístupy v modelu rankingu, vazby, Edice a slotu. Na cestě od výpočtu k poslednímu použití se metadata nemění. `run_calendar` je i u zmrazeného modelu měnitelný slovník. Proto každý snapshot stále dostává vlastní slovník a otisk po návratu z validace nesmí pocházet z této tabulky. Při budoucí možnosti mutace uvnitř validátoru by bylo nutné tento předpoklad přezkoumat. H také závisí na soukromém rozhraní `replay_scope._memo`. Při změně klíčů nebo způsobu zápisu je třeba znovu ověřit omezení na dva typy a vyloučení uložených výsledků kontrol.
- Ani dva shodné obsahy rankingu se mezi různými objekty neslučují. V S1W6 je jen jeden obsah rankingu a 16 odlišných vazeb. Zachováváme ověření každého řádku, týdne, Edice i otisků. Žádná důvěra v deklarované `input_fingerprint` nebo vnější ID. Platí i kontrola kanonických bajtů událostí z G při K‑24 včetně odmítnutí duplicitních klíčů.

## Srovnání po jednotlivých krocích

[Nový ovladač](../../../scripts/experiment_gen2_validation.py) předává oběma variantám původní roli G z [nezměněného měřicího programu z #2114](../../../scripts/experiment_gen2_restart.py). Vždy je zapnuté G a mění se pouze prostředí `G2_CP_RANKING=0/1`. Každý záznam `start` uvádí jeho hodnotu. Nezávislé profily kontrolují i skutečný stav přepínače při vstupu do dekodéru. V porovnání se nepoužívá E ani F.

1. Na [částečném S0W6](partial.jsonl) zbývají tři ze čtyř zápasů. Dokončí se první slot, Save, nové otevření a další dva zápasy s druhým Save. Před každou velkou sérií stejný postup ověřuje varianty G a H, v S1W6 se 64 a poté 32 zápasy, v S0W11 se 32 a poté 16 zápasy.
2. V přípravných dvojicích G/H se ukládají dočasné originální bajty prvního G. Porovnáváme kompaktní vstup do workerů, pořadí ID, dělení mezi čtyři workery a vrácené bajty přijatých zápasů včetně rally, časové osy a staminy. Každý zápas se porovnává v témže bodě před restartem i po něm. Zvlášť se porovnává úplná kanonická událost z ledgeru proti modelu po otevření. JSONL uchovává délky a SHA‑256.
3. Každý pokus se porovnává přímo s `0-2G` z [#2114](../experiment_gen2_restart_decode/README.md). Ověřuje se čtveřice ID revize, kořen ledgeru, produkční otisk checkpointu a otisk Tour při otevření, po přijetí a po Save. Dále Preview, požadavek a výsledek příkazu, SHA‑256 souboru mezi prvním Save a pokračováním, počty zápasů a provoz poolu. V čistém běhu je observer vypnutý. Porovnání obsahu proběhne po druhém Save.
4. Odlišný obsah, změna měřeného checkoutu, převzetí výpočtu rodičem, restart workeru nebo obnova neuloženého draftu zastaví sérii. Samostatný [přepočet archivu](report.py) kontroluje pořadí, úplnost, přepínače, otisky ovladačů, shodu s původním G, počty kontrol i výpočtů otisků a malou stopu Restore.

## Měřicí hranice

Na jednom stroji postupně čtyři bloky G/H/H/G v každém scénáři. Jeden pokus vždy začíná kopií původní SQLite s kontrolou SHA‑256, bez WAL. Následují dva nové interprety a dva nové pooly. Systémová cache souborů se nemaže. Žádné pokusy s profilerem, tracerem paměti nebo pozorovatelem obsahu workerů nevstupují do průměrů.

- **Restart** je doba vytvoření ovladače ve druhém interpretu od zavolání továrny až po dokončení sémantického otevření. Zahrnuje opožděné importy, založení poolu a spojení. `semantic` je užší čas samotného `_load_head`.
- **Průchod** začíná před spuštěním prvního interpretu a končí dokončením restartu. Zahrnuje první Open, Preview a Execute slotu, Save, ukončení prvního poolu a procesu, oba starty a mezilehlou režii. `from_open` počítá čas až od dokončení prvního Open.
- **Další slot** měří celé volání `_Driver.step` včetně Preview, Execute a prvního použití nového poolu po restartu. Následující Save je samostatný interval. Před dalším slotem se ověří hash databáze po prvním Save. Doba ověření SHA se do tří hlavních metrik nezapočítává. `incl_next` je součet průchodu, dalšího slotu a dalšího Save. `incl_hash` měří uplynulý čas až po druhý Save včetně kontroly souboru. `next_other` je další slot po odečtení času `SlotPool.compute`.
- **CPU** je procesní čas rodiče. Pro průchod sčítáme změřené intervaly obou Open, prvního slotu a Save. CPU při startu a ukončení interpretů, řízení série a výpočtech workerů se k nim nepřičítá. **Špička RSS** je maximum procesu od jeho spuštění do konce uvedeného bodu. U průchodu bereme větší z maxim obou rodičů do konce prvního Save a restartu. RSS po dalším slotu obsahuje i restart. JSONL uvádí `hwm_kib` v KiB a samostatně `worker_hwm_mb` jako součet maxim workerů, ke kterým nemuselo dojít současně.
- Osm párových procent na scénář porovnává 2H s 1G a 3H se 4G v témže bloku. Celková procenta jsou `100 × (průměr H / průměr G − 1)` z plné přesnosti. Zvlášť uvádíme medián procent párových změn a jejich rozptyl mezi páry. Vzorky na jednom stroji popisují tyto dva stavy. Nelze z nich předpovědět výkon celé sezony.

## Testy a ověření izolace

| Běh | Výsledek | Doba |
|---|---:|---:|
| [Cílené testy před měřením](focused.txt) | 5 prošlo | 189,07 s |
| [Gen II ve výchozím prostředí](pytest.txt) | 51 prošlo | 462,14 s |
| [Gen II s G2_CP_TAGGED=1 a G2_CP_RANKING=1](pytest-h.txt) | 51 prošlo | 474,35 s |

Cílené testy proběhly se stejnou implementací těsně před testovacím commitem `128aacf96`. Obě celé sady běžely přímo na něm. V každém úplném běhu se objevilo 1 415 upozornění SQLAlchemy typu `SADeprecationWarning` na starší rozhraní `PoolEvents.reset`. Cílené testy jich mají 314. Všechny vybrané testy doběhly. Příznaky zdědí proces pytest. Testy rozlišující varianty je uvnitř explicitně nastavují a některé podřízené procesy prostředí čistí. Variantu H v samostatných procesech proto ověřují i profily a pokračování.

- [Soukromá tabulka](../../../tests/experiment_gen2/test_g2_checkpoint_ranking.py) se po návratu i po výjimce vyprázdní. Ověřená vnější hodnota se do vnitřní validace nedostane. Vnější kontext se po skončení obnoví beze změny. Test pokrývá i 65. objekt, který se při opakovaném přístupu počítá znovu, a vyloučení jiných položek.
- [Poškození a mutace](../../../tests/experiment_gen2/test_g2_k27.py#L494) zahrnují devět změn uvnitř druhé Edice při zachování deklarovaného vstupního otisku. Test přepočítá všechny nadřazené klíče úložiště. Mění body, pořadí, Run, větev, týden, vazbu na jinou Edici se stejným rankingem a otisk pole. Zkouší i nadbytečný klíč a nesprávný typ. H při otevření vrátí stejný seznam chyb přísné validace jako adaptér G při čtení téhož textu. Porovnání zahrnuje umístění a druh chyby, vynechává obsah vstupu a kontext výjimky.
- Nad G i H se ověřuje i odmítnutí poškozených událostí a nejednoznačných dat. Při změně vnořeného kalendáře po otevření se přepočítá otisk snapshotu i vazby. Druhá Edice a nové přečtení téhož textu zůstanou beze změny. Navazuje platné pokračování a nové otevření.
- [Dva souběžné Runy](../../../tests/experiment_gen2/test_g2_slot_isolation.py#L271) se na bariéře potkají uprostřed čtení dvou různých slotů. Obě tabulky smějí obsahovat jen lokální objekty a po návratu žádná nezůstane aktivní. Následuje porovnání sériového a překrývajícího se běhu při různých kombinacích sdílení rankingu slotu. Ve druhé sadě je sériová kontrola G a souběžné otevření H.
- Na malé SQLite před Season Transition se [G](trace-g.jsonl) i [H](trace-h.jsonl) shodují bajt po bajtu se [stopou G z #2114](../experiment_gen2_restart_decode/trace-g.jsonl). V 64 řádcích je 25 příkazů včetně čtyř dalších slotů, čtyř Week Transition a jedné Season Transition, 21 Save a deset kontrol historie. Po rozvětvení následuje izolované pokračování, dvakrát Restore s otevřením a pokračováním a audit obou větví přehráním 30 a 22 kroků.
- SHA‑256 vstupní SQLite je `c68717b55ecf69bc67016e7fdedb3f327005669c599b03229f11e0f089c7fc10`, obou stop `632990536f013b866f412161fe81af7f0a3a83afe282d0c29267a5d68283bfb0` a obou výsledných SQLite `888713d303c55037279e5cd31891856b6089fef0e6f2e2adeb7adfdaa051cae9`. Při vytvoření nové fixture se může změnit ID revize. Pro přímé porovnání je proto nutné použít dvě kopie stejného vstupu.

Na měřeném SHA prošly [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48997059820) včetně [Backend PR critical](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48997059820/job/150704810668) a [SonarCloud](https://github.com/Jasmetk0/squash-tour-beta/runs/150705165359) s nulou nových nálezů. Úlohy pro frontend, World Package a čistě dokumentační kontrolu byly přeskočeny. Výsledky platí pro tento experiment.

```bash
set -e
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/src:$PWD/scripts:$PWD"
G2_CP_TAGGED=1 G2_CP_RANKING=1 GITHUB_EVENT_NAME=gen2_l5_acceptance python -m pytest tests/experiment_gen2/test_g2_checkpoint_ranking.py tests/experiment_gen2/test_g2_k27.py::test_tagged_checkpoint_open_strict_rejection_and_continuation tests/experiment_gen2/test_g2_slot_isolation.py --tb=short --durations=6 > ../validation-focus.log 2>&1
(
  export G2_L5=1 G2_SHARE=1 G2_INCR=1 G2_K27=1 G2_PARALLEL=4 G2_PARALLEL_TRANSFER=json G2_PARALLEL_INPUT=compact G2_SLOT_RANKING=1 G2_L5_PAGE=2 G2_CP_TAGGED=1
  source_db="$tmp/pytest/k270/before-season.sqlite"
  test ! -e "$source_db-wal"
  sha256sum "$source_db"
  for h in 0 1; do
    test ! -e "$tmp/h-trace-$h.l5"
    cp "$source_db" "$tmp/h-trace-$h.l5"
    cmp "$source_db" "$tmp/h-trace-$h.l5"
    G2_CP_RANKING="$h" python scripts/experiment_gen2_k27_check.py trace "$tmp/h-trace-$h.l5" --weeks 1 --branches --audit > "../validation-trace-$h.jsonl"
    sha256sum "../validation-trace-$h.jsonl" "$tmp/h-trace-$h.l5"
  done
  python scripts/experiment_gen2_k27_check.py compare ../validation-trace-0.jsonl ../validation-trace-1.jsonl
  cmp "$tmp/h-trace-0.l5" "$tmp/h-trace-1.l5"
  cmp ../validation-trace-0.jsonl ../validation-trace-1.jsonl
  cmp ../validation-trace-0.jsonl docs/diagnostics/experiment_gen2_restart_decode/trace-g.jsonl
  sha256sum "$source_db"
)
GITHUB_EVENT_NAME=gen2_l5_acceptance python -m pytest tests/experiment_gen2 --durations=8 --tb=short -v > ../validation-suite.log 2>&1
G2_CP_TAGGED=1 G2_CP_RANKING=1 GITHUB_EVENT_NAME=gen2_l5_acceptance python -m pytest tests/experiment_gen2 --durations=8 --tb=short -v > ../validation-suite-h.log 2>&1
# Po přidání archivu, pouze se standardní knihovnou
python -I -S docs/diagnostics/experiment_gen2_checkpoint_ranking/report.py
```

## Vstupy a opakování

Základem je [#2114](https://github.com/Jasmetk0/squash-tour-beta/pull/2114), větev `experiment/gen2-restart-decode-20261212`. Při převzetí jsem prošel otevřené PR a vzdálené větve Gen II. #2031, #2046, #2082, #2088, #2092, #2096, #2106 a #2114 se nepřekrývaly s touto úpravou výpočtu otisků v dekodéru. Před předáním jsem přehled znovu ověřil. #2112 zůstalo uzavřené. [#2117](https://github.com/Jasmetk0/squash-tour-beta/pull/2117) se týká ověřování v běžném enginu a výslovně vylučuje Gen II. Při převzetí byl poslední commit `buuk` `423242eaa1f41991f7365f48de759251e5da34aa`. Všechny pokusy proběhly na samostatné experimentální větvi bez celosezonního benchmarku.

| Účel | Git SHA |
|---|---|
| Původní G a referenční archiv | `6d621b560c77fbde26520c4e9dad2bffa4f8f652` |
| Profil G, stejný runtime jako v #2114 | `5f279dd4c8a608716bdcc4ef748e1e082605ca42` |
| Implementace H, profil H a malý S0W6 | `f24b9b491e2fc2c902c1fef5512c643ce16f1aca` |
| G i H, čisté série, obě stopy Restore a úplné testy | `128aacf960fcc96067955f8a480e23cad0b228aa` |

Linux 6.18.64 x86_64, glibc 2.41, AMD EPYC 9V45, kvóta 4 CPU, 16 GiB RAM. CPython 3.11.16, SQLite 3.53.1, Pydantic 2.13.5, pydantic-core 2.46.5 a SQLAlchemy 2.1.4. Na obou velkých vstupech je 1 040 hráčů a 16 Edic s pavoukem pro osm hráčů. Malý S0W6 má 32 hráčů, dvě Edice po čtyřech. Seed příkazu je 231, uložené konfigurace a semena Edic i zápasů se přebírají beze změny. Pokusy se spouštěly místně postupně na stejném stroji. Měření obou scénářů včetně přípravných dvojic probíhalo 12. prosince 2026 v 16:22–16:57 UTC, doplňková diagnostika pokračování v 16:57–17:07 UTC.

| SQLite | Bajtů | SHA‑256 |
|---|---:|---|
| S1W6 před 64, g2-drive-002626 | 1 615 810 560 | `91d56ec6813b292da949c08152e0cc44b50d5ad981765309d66dff659d7cecb3` |
| [S1W6 po 64](../experiment_gen2_restart_decode/late-prep.jsonl) | 1 628 606 464 | `794a713cfd543c8fdff5122d5e2a82f4041d2b8ebcacd5b8e022be2cfd17a57a` |
| S0W11 před 32, g2-drive-000285 | 68 853 760 | `2b83873f56aea12e4f13d0b35a57dc8459519b32cc1ce9b94488360dceb5a41f` |
| [S0W11 po 32](../experiment_gen2_restart_decode/semi-prep.jsonl) | 72 212 480 | `0c187a9457d484f00cb754ddec4e61fe8325de62115d7d0c08e73846900cfa66` |
| S0W6 částečný, g2-drive-000026 | 1 314 816 | `08ec1d0fc16b014e417a15ebc76d2e04ad63893d85ffb6cfb5f1a66dca85b15a` |

Soubory před prvním slotem i připravené revize po Save jsou přesně stejné jako při [měření #2114](../experiment_gen2_restart_decode/README.md). Odtud pocházejí i příkazy pro vytvoření kopií `$tmp/late.l5`, `$tmp/semi.l5` a malé SQLite před Season Transition. Objemné databáze nejsou v Gitu. Opakování výkonových měření vyžaduje místní vstupy uvedené v tabulce. K přepočtu uloženého archivu stačí Python a soubory v repozitáři.

Ovladače čistí zděděné příznaky enginu a používají `G2_L5=1 G2_SHARE=1 G2_INCR=1 G2_K27=1 G2_PARALLEL=4 G2_PARALLEL_TRANSFER=json G2_PARALLEL_INPUT=compact G2_SLOT_RANKING=1 G2_CP_TAGGED=1`. Změna mezi G a H je pouze v `G2_CP_RANKING`. Níže uvedené etapy probíhají postupně v čistém checkoutu uvedeného SHA se stejným aktivním prostředím, novými cestami pro výstupy a již připraveným adresářem `$tmp` z #2114. SHA se mění pouze mezi etapami.

```bash
set -e
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/src:$PWD/scripts:$PWD"
# 5f279dd4c pro G, poté f24b9b491 pro H
profile_checkpoint() {
  for mode in clock calls memory; do
    for plan in late semi; do
      python scripts/experiment_gen2_validation_profile.py "$plan" "$tmp/$plan.l5" "$mode" "$1" > "../validation-$plan-$1-$mode.jsonl"
    done
  done
}
profile_checkpoint G
# f24b9b491
profile_checkpoint H
python scripts/experiment_gen2_validation.py partial ../ret-partial2.l5 --repeats 0 > ../validation-partial.jsonl
# 128aacf96
python scripts/experiment_gen2_validation.py late ../slot-ready.l5 --repeats 4 > ../validation-late.jsonl
python scripts/experiment_gen2_validation.py semi ../ret-semi.l5 --repeats 4 > ../validation-semi.jsonl
# Tentýž měřený checkout doplněný o skript continuation.py z tohoto archivu
for plan in late semi; do
  for i in 1 2; do
    for arm in 1G 2H 3H 4G; do
      python docs/diagnostics/experiment_gen2_checkpoint_ranking/continuation.py "$plan" "$tmp/$plan.l5" "$i-$arm"
    done
  done > "../validation-$plan-continuation.jsonl"
done
```

SHA‑256 [profilu](../../../scripts/experiment_gen2_validation_profile.py) je `0ed40c1fb9a3fc6f041d310500d85cbb610e9622d69ff5fa7d2de845d29d2dea`, [ovladače série](../../../scripts/experiment_gen2_validation.py) `b74099627ed67bab920d601eb063bc295649b0bbb9599881db2684755bb5af98` a [původního podřízeného programu](../../../scripts/experiment_gen2_restart.py) `bd6e51ac42a81627c73acb89c1758ccd50c4e7b0ef88e4a29581600d2a7ef23c`. Samostatný [pozorovatel pokračování](continuation.py) byl přidán do archivu odděleně od měřených souborů. Jeho SHA‑256 je `064d2288a3c05e7747a0ef5db43fa37732d2e92e44326558f7c373a6f3d26e36`.
